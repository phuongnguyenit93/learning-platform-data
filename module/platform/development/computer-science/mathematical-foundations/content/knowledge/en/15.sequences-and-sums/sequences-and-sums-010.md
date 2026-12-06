# Finite products, factorials, and binomial coefficients

When counting the number of arrangements, choosing groups, constructing strings, or analyzing an expression, we frequently encounter multiplications of many consecutive factors. Finite product notation helps write those multiplications compactly. Factorials describe the number of ways to arrange distinct elements, while binomial coefficients describe the number of ways to choose a group when order does not matter. These three concepts connect mathematical notation with counting problems in computer science.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Understanding finite products, factorials, and binomial coefficients helps model choice spaces, analyze the number of configurations, and use combinatorial formulas accurately.

## 1. Finite product notation

Given a sequence of numbers \(a_m,a_{m+1},\ldots,a_n\). The product of the elements in the index range from \(m\) to \(n\) is written using the uppercase Pi symbol:

\[
\prod_{i=m}^{n}a_i
=a_m\cdot a_{m+1}\cdots a_n.
\]

Examples:

\[
\prod_{i=1}^{4}i=1\cdot2\cdot3\cdot4=24,
\]

\[
\prod_{i=2}^{5}(i+1)=3\cdot4\cdot5\cdot6=360.
\]

The index \(i\) is the running variable, \(m\) is the lower bound, \(n\) is the upper bound, and \(a_i\) is the factor at position \(i\). This notation plays a role analogous to the summation notation \(\sum\), except the operation performed is multiplication.

### Number of factors

When \(m\leq n\), the number of factors in the product is:

\[
n-m+1.
\]

For example, \(\prod_{i=3}^{7}a_i\) has five factors: \(a_3,a_4,a_5,a_6,a_7\). One must pay attention to the number of factors when pulling a constant out of a product.

### Empty product

A product containing no factors is defined by convention to equal \(1\):

\[
\boxed{\prod_{i\in\varnothing}a_i=1.}
\]

This is called the **empty product**. This convention matches the role of the multiplicative identity: multiplying a product by \(1\) does not change its value. It also keeps combinatorial formulas and product formulas working uniformly in the case of choosing zero elements.

For instance, \(\prod_{i=1}^{0}i=1\) by convention that no indices are taken. When encountering a lower bound greater than the upper bound, check the convention of the text or problem; in standard finite product formulas, an empty index range has product equal to \(1\).

## 2. Properties of finite products

Because multiplication of real numbers is associative and commutative, finite products have several familiar transformation rules.

### Splitting a product into two segments

For \(m\leq r<n\):

\[
\prod_{i=m}^{n}a_i
=
\left(\prod_{i=m}^{r}a_i\right)
\left(\prod_{i=r+1}^{n}a_i\right).
\]

Example:

\[
\prod_{i=1}^{5}i
=
\left(\prod_{i=1}^{3}i\right)
\left(\prod_{i=4}^{5}i\right)
=6\cdot20=120.
\]

This rule is useful when splitting an expression into easy-to-compute parts or when proving formulas by induction.

### Pulling out a common factor

If there are \(N=n-m+1\) factors, then:

\[
\prod_{i=m}^{n}(c\,a_i)
=c^N\prod_{i=m}^{n}a_i.
\]

The constant \(c\) appears once in each factor, so after pulling it out we obtain \(c^N\), not just \(c\).

Example:

\[
\prod_{i=1}^{3}(2a_i)
=8a_1a_2a_3.
\]

### Product of two factor sequences

\[
\left(\prod_{i=m}^{n}a_i\right)
\left(\prod_{i=m}^{n}b_i\right)
=
\prod_{i=m}^{n}(a_i b_i).
\]

The two expressions differ only in how factors are grouped. This property applies when both products have the same index set.

### Reordering the factors

If a product contains the same set of factors, changing the order of multiplication does not change the result. However, when writing a product by index, one must ensure no factors are unintentionally omitted or repeated.

## 3. Factorials

For a non-negative integer \(n\), the **factorial** of \(n\), denoted \(n!\), is the product of positive integers from \(1\) to \(n\):

\[
n!=\prod_{i=1}^{n}i
=1\cdot2\cdot3\cdots n.
\]

We define by convention:

\[
\boxed{0!=1.}
\]

Some initial values:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 7 | 5.040 |

Example:

\[
5!=1\cdot2\cdot3\cdot4\cdot5=120.
\]

### Recurrence formula

For \(n\geq1\):

\[
\boxed{n!=n\cdot(n-1)!}
\]

and the initial value is \(0!=1\). This formula allows computing factorials using loops or recursion.

Example:

\[
6!=6\cdot5!=6\cdot120=720.
\]

### Why is \(0!=1\)?

There are two compatible ways to view this:

1. By the empty product, \(0!=\prod_{i=1}^{0}i=1\).
2. There is exactly one way to arrange the empty set: place no element in any position. Since factorial counts permutations, that number of ways is \(1\).

This convention also makes the recurrence formula hold at \(n=1\):

\[
1!=1\cdot0!=1.
\]

### Factorials grow very fast

Each time \(n\) increases by one unit, the factorial is multiplied by \(n\). For instance, \(10!=3.628.800\), while \(20!\) is already much larger. Therefore, when computing in a program, fixed-size integer types can overflow even for relatively small \(n\).

## 4. Factorials and permutation problems

A **permutation** of \(n\) distinct elements is an arrangement of all \(n\) elements in order.

To arrange \(n\) elements:

- The first position has \(n\) choices.
- The second position has \(n-1\) remaining choices.
- The third position has \(n-2\) remaining choices.
- Continue until the last position has only one choice left.

By the product rule:

\[
n(n-1)(n-2)\cdots1=n!.
\]

Therefore the number of permutations of \(n\) distinct elements is:

\[
\boxed{P(n)=n!.}
\]

For example, four different books have:

\[
4!=24
\]

ways to be arranged on a straight shelf.

### Choosing and arranging a subset

If choosing and arranging \(k\) elements from \(n\) distinct elements, with \(0\leq k\leq n\), the number of ways is:

\[
P(n,k)=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

This is the number of **\(k\)-permutations**. When \(k=0\), the product is the empty product equal to \(1\), consistent with the formula:

\[
P(n,0)=\frac{n!}{n!}=1.
\]

For example, choosing three people out of eight to hold three different positions (team leader, secretary, treasurer) has:

\[
P(8,3)=8\cdot7\cdot6=336
\]

ways. Because the positions are different, changing the order of the people holding the offices produces a different outcome.

## 5. Binomial coefficients

A **\(k\)-combination of \(n\) elements** is a subset of \(k\) elements chosen from \(n\) distinct elements. In a combination, the order of selection does not matter.

The number of combinations is denoted:

\[
\binom{n}{k}
\]

and read as “\(n\) choose \(k\)”. For \(n\geq0\) and \(0\leq k\leq n\):

\[
\boxed{\binom{n}{k}=\frac{n!}{k!(n-k)!}.}
\]

This is the **binomial coefficient** (or combination coefficient).

### Why divide by \(k!\)?

First, choosing and arranging \(k\) elements from \(n\) elements has:

\[
P(n,k)=\frac{n!}{(n-k)!}
\]

ways. However, each group of \(k\) elements is counted \(k!\) times, once for each ordering of that same group. Because order does not matter, we divide by \(k!\):

\[
\binom{n}{k}
=\frac{P(n,k)}{k!}
=\frac{n!}{k!(n-k)!}.
\]

### Example

A group has 10 people. The number of ways to choose 3 people to join a team, without assigning roles, is:

\[
\binom{10}{3}
=\frac{10!}{3!\,7!}
=\frac{10\cdot9\cdot8}{3\cdot2\cdot1}
=120.
\]

If the three people are assigned three different offices, the result is \(P(10,3)=720\), because then the order of roles is meaningful. This is a point to determine before choosing a formula.

## 6. Properties of binomial coefficients

### Two boundary cases

\[
\boxed{\binom{n}{0}=1,\qquad \binom{n}{n}=1.}
\]

There is only one way to choose zero elements: choose the empty set. There is also only one way to choose all \(n\) elements: take the whole set.

### Symmetry

\[
\boxed{\binom{n}{k}=\binom{n}{n-k}.}
\]

Choosing \(k\) elements to include in the group is equivalent to choosing \(n-k\) elements to leave outside the group. Both descriptions specify the same partition of the set into the chosen group and its complement.

Example:

\[
\binom{10}{3}=\binom{10}{7}=120.
\]

### Pascal's identity

For \(1\leq k\leq n-1\):

\[
\boxed{\binom{n}{k}
=\binom{n-1}{k-1}+\binom{n-1}{k}.}
\]

**Combinatorial explanation:** select one special element in a set of \(n\) elements. Each group of \(k\) elements belongs to exactly one of two cases:

- Contains the special element: choose \(k-1\) more elements from the remaining \(n-1\) elements, which has \(\binom{n-1}{k-1}\) ways.
- Does not contain the special element: choose all \(k\) elements from the remaining \(n-1\) elements, which has \(\binom{n-1}{k}\) ways.

The two cases are disjoint and cover all possible groups, so adding the two counts gives Pascal's identity.

### Ratio recurrence formula

For \(1\leq k\leq n\):

\[
\boxed{\binom{n}{k}
=\binom{n}{k-1}\frac{n-k+1}{k}.}
\]

This formula follows directly from the factorial expression. It is often used to compute coefficients sequentially in the same row of Pascal's triangle. The final result is always an integer even though intermediate expressions look fractional.

## 7. Pascal's triangle

Pascal's triangle arranges binomial coefficients row by row. The \(n\)-th row contains:

\[
\binom{n}{0},\binom{n}{1},\ldots,\binom{n}{n}.
\]

Each interior entry equals the sum of the two entries directly above it according to Pascal's identity:

~~~text
                 1
               1   1
             1   2   1
           1   3   3   1
         1   4   6   4   1
       1   5  10  10   5   1
~~~

For example, the \(5\)-th row is:

\[
1,\ 5,\ 10,\ 10,\ 5,\ 1.
\]

Therefore:

\[
\binom{5}{0}=1,\quad
\binom{5}{1}=5,\quad
\binom{5}{2}=10.
\]

Pascal's triangle provides a way to compute binomial coefficients without computing large factorials separately. It also visually displays the symmetry of binomial coefficients.

## 8. The binomial theorem

For a non-negative integer \(n\), expanding the power of a sum of two variables has the form:

\[
\boxed{
(x+y)^n
=\sum_{k=0}^{n}\binom{n}{k}x^{n-k}y^k.
}
\]

This is the **binomial theorem**. The coefficient of the term \(x^{n-k}y^k\) is precisely the number of ways to choose \(k\) factors \(y\) out of the \(n\) factors of the product:

\[
(x+y)^n
=\underbrace{(x+y)(x+y)\cdots(x+y)}_{n\text{ factors}}.
\]

Each time we expand, we pick \(x\) or \(y\) from each parenthesis. To form a term containing \(k\) factors \(y\), we need to choose \(k\) positions out of \(n\) positions; there are \(\binom{n}{k}\) ways. Thus the coefficient of that term is \(\binom{n}{k}\).

### Expansion examples

With \(n=3\):

\[
(x+y)^3=x^3+3x^2y+3xy^2+y^3.
\]

With \(n=4\):

\[
(x+2y)^4
=x^4+8x^3y+24x^2y^2+32xy^3+16y^4.
\]

The coefficients \(1,4,6,4,1\) come from the \(4\)-th row of Pascal's triangle; powers of \(2y\) produce the additional factors \(2^k\).

### Some corollaries

Setting \(x=y=1\):

\[
\boxed{\sum_{k=0}^{n}\binom{n}{k}=2^n.}
\]

Both sides count the number of subsets of an \(n\)-element set. The left-hand side sums the number of subsets by size \(k\); the right-hand side is the number of ways to independently decide whether to include or exclude each element.

For \(n\geq1\), setting \(x=1,y=-1\):

\[
\sum_{k=0}^{n}(-1)^k\binom{n}{k}=0.
\]

This corollary can also be understood from the fact that subsets of even and odd sizes balance in number when \(n\geq1\).

## 9. Selection with repetition and without repetition

When solving counting problems, one must determine whether an element can be chosen multiple times.

| Situation | Does order matter? | Common formula |
|---|---|---|
| Choosing \(k\) distinct elements, order ignored | No | \(\binom{n}{k}\) |
| Choosing \(k\) distinct elements, order matters | Yes | \(P(n,k)=\frac{n!}{(n-k)!}\) |
| Choosing \(k\) times from \(n\) types, repetition allowed, order ignored | No | \(\binom{n+k-1}{k}\), with \(n\geq1\) |
| Choosing \(k\) times from \(n\) types, repetition allowed, order matters | Yes | \(n^k\) |

For example, choosing 3 different types of pastries from 8 types, taking at most one of each type, has \(\binom{8}{3}\) ways. If multiple pastries of the same type can be taken and only the count of each type matters, the number of choices is \(\binom{8+3-1}{3}=\binom{10}{3}\).

Do not use the standard combination formula \(\binom{n}{k}\) when repetition is allowed, because that formula assumes the chosen elements are distinct.

## 10. Applications in computer science

### Counting subsets and configurations

A set with \(n\) elements has \(2^n\) subsets. If only subsets with exactly \(k\) elements are of interest, the count is \(\binom{n}{k}\). This arises when selecting a feature set, selecting a vertex set, or determining which positions are turned on in a configuration.

For example, an \(8\)-bit string with exactly three bits equal to \(1\) is determined by choosing three positions out of eight positions:

\[
\binom{8}{3}=56.
\]

### Counting processing orders

If \(n\) distinct tasks must be executed in a linear order with no dependency constraints, the number of possible orders is \(n!\). For \(n=5\), there are \(120\) orders.

If only \(k\) tasks need to be chosen to place into an ordered queue, the number of ways is \(P(n,k)\). If only the group of selected tasks needs to be identified, the number of ways is \(\binom{n}{k}\).

### Counting test cases

Suppose there are \(n\) Boolean flags and every configuration with exactly \(k\) flags turned on must be tested. The number of configurations to test is \(\binom{n}{k}\), instead of all \(2^n\) configurations. This counting helps estimate the size of a test suite under a specific condition.

### Complexity analysis

Algorithms that enumerate all subsets may have to examine \(2^n\) configurations. An algorithm that examines only subsets of size \(k\) has \(\binom{n}{k}\) cases. When \(k\) is fixed and small relative to \(n\), this number of cases can be much smaller than \(2^n\); when \(k\) is near \(n/2\), the binomial coefficient reaches the largest value in its row.

Therefore, binomial coefficients help accurately describe the number of candidates an algorithm needs to examine.

## 11. Computing factorials and binomial coefficients in programs

### Computing factorials iteratively

Java example using the BigInteger class to avoid overflow of fixed-size integer types:

~~~java
import java.math.BigInteger;

static BigInteger factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    BigInteger result = BigInteger.ONE;
    for (int i = 2; i <= n; i++) {
        result = result.multiply(BigInteger.valueOf(i));
    }
    return result;
}
~~~

The loop starts with \(1\), which is the value of the empty product. If \(n=0\) or \(n=1\), the loop does not execute and the result remains \(1\).

### Computing binomial coefficients via reduced product

Computing \(n!/(k!(n-k)!)\) directly can create huge factorials even when the final result is smaller. We can use:

\[
\binom{n}{k}
=\frac{n(n-1)\cdots(n-k+1)}{k!}
\]

and compute with \(k'=\min(k,n-k)\) thanks to symmetry. The following Java code uses BigInteger:

~~~java
import java.math.BigInteger;

static BigInteger binomial(int n, int k) {
    if (n < 0 || k < 0 || k > n) {
        throw new IllegalArgumentException("Require n >= 0 and 0 <= k <= n");
    }

    int r = Math.min(k, n - k);
    BigInteger result = BigInteger.ONE;

    for (int i = 1; i <= r; i++) {
        BigInteger numerator = BigInteger.valueOf(n - r + i);
        result = result.multiply(numerator)
                       .divide(BigInteger.valueOf(i));
    }
    return result;
}
~~~

At step \(i\), the value before updating is \(\binom{n-r+i-1}{i-1}\). Multiplying by \((n-r+i)/i\) gives exactly \(\binom{n-r+i}{i}\), so the division at each step is exact and intermediate results are always integers.

### Complexity and numeric limits

- The loop computing \(n!\) performs \(O(n)\) big-integer multiplications.
- The calculation of \(\binom{n}{k}\) above performs \(O(\min(k,n-k))\) iterations.
- Actual cost also depends on the bit length of the result and the big-integer multiplication/division algorithm.
- Fixed-width integer types can overflow; use BigInteger when exact results are needed for large inputs.
- If only the result modulo an integer is needed, specialized modular algorithms can be used; do not arbitrarily divide after taking modulo because division may not be invertible.

## 12. Procedure for choosing a counting formula

Before applying factorials or binomial coefficients, answer these questions:

1. How many distinct elements are there initially?
2. How many elements are being chosen?
3. Does the order of the chosen elements change the outcome?
4. Can an element be chosen multiple times?
5. Are there additional constraints such as fixed positions, mandatory groups, or excluded groups?

If choosing \(k\) distinct elements and order matters, use \(P(n,k)\). If order does not matter, use \(\binom{n}{k}\). If arranging all \(n\) elements, use \(n!\). If repetition is allowed, model the number of types and the role of order before selecting a formula.

After computing, check the valid parameter domain and compare against a small case that can be listed directly.

## 13. Self-check exercises

**Exercise 1.** Write \(\prod_{i=2}^{5}i\) as an ordinary multiplication and compute the result.

**Exercise 2.** Explain why the empty product is defined by convention to equal \(1\), and state what \(0!\) equals.

**Exercise 3.** How many ways are there to arrange 6 distinct books on a shelf?

**Exercise 4.** From 9 candidates, how many ways are there to choose a team leader, a secretary, and a treasurer?

**Exercise 5.** From 9 candidates, how many ways are there to choose a group of 3 people if no roles are distinguished?

**Exercise 6.** Prove \(\binom{n}{k}=\binom{n}{n-k}\) by explaining in terms of subsets and complements.

**Exercise 7.** Use Pascal's identity to compute \(\binom{6}{2}\).

**Exercise 8.** A 10-bit string has exactly 4 bits equal to \(1\). How many such strings are there?

### Suggested answers

1. \(\prod_{i=2}^{5}i=2\cdot3\cdot4\cdot5=120\).
2. The empty product is the multiplicative identity, so it equals \(1\). Hence \(0!=1\).
3. \(6!=720\) ways.
4. The three offices are distinct so order matters: \(P(9,3)=9\cdot8\cdot7=504\) ways.
5. No roles are distinguished so order does not matter: \(\binom{9}{3}=9!/(3!6!)=84\) groups.
6. Each subset of \(k\) elements uniquely determines a complement of \(n-k\) elements and vice versa. The two sets of choices have the same number of elements, so the two coefficients are equal.
7. \(\binom{6}{2}=\binom{5}{1}+\binom{5}{2}=5+10=15\).
8. Choose 4 positions out of 10 positions to place bit \(1\): \(\binom{10}{4}=210\) strings.

## Conclusion

Finite product notation represents multiplying a sequence of factors by index; the empty product is defined by convention to equal \(1\). The factorial is the product of positive integers up to \(n\), and also counts the number of permutations of \(n\) distinct elements. The binomial coefficient \(\binom{n}{k}\) counts the number of ways to choose \(k\) elements when order does not matter, possessing symmetry and Pascal's recurrence properties. The binomial theorem connects binomial coefficients to expanding powers of a sum of two variables. When solving counting problems, clearly identifying order, repetition possibility, and the number of chosen elements is essential for using the right formula.
