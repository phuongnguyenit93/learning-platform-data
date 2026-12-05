# Dropping constants and lower-order terms under valid conditions

## Dropping constants and lower-order terms under valid conditions

When analyzing algorithms, we often simplify a time expression such as:

\[
T(n)=7n^2+4n+20
\]

into:

\[
T(n)=\Theta(n^2)
\]

This simplification is based on dropping constant coefficients and terms that grow slower than the dominant term. However, this is a conclusion about behavior when the input size is sufficiently large, not a rule for arbitrarily deleting every number or every term in an expression. Constants must genuinely be independent of the input size, terms must be considered on the same variable domain, and algebraic cancellation must not be overlooked.

This lesson belongs to the **Asymptotic Notation** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

After this lesson, learners will be able to:

- Explain why constant coefficients do not change the asymptotic growth order.
- Determine when one term can be ignored relative to another term.
- Distinguish O, Ω, and Θ when simplifying expressions.
- Check conditions on the variable domain, non-negativity, and independence of constants.
- Identify cases where terms must not be dropped, especially when cancellation occurs or multiple parameters change together.
- Distinguish asymptotic conclusions from actual running time on finite inputs.

## 1. Meaning of dropping constants and lower-order terms

Asymptotic notation describes the growth rate of a function as the input size approaches infinity. When comparing two functions, we care which function grows faster in the long run, rather than their exact values at a small input.

Consider:

\[
T_1(n)=5n^2+3n+8
\]

and:

\[
T_2(n)=100n^2+900n+500
\]

Both functions have the highest-order term n². When n is sufficiently large, the linear and constant terms become small compared to n². The coefficients 5 and 100 change the magnitude of the time, but do not change the growth order.

Therefore:

\[
T_1(n)=\Theta(n^2),\qquad
T_2(n)=\Theta(n^2)
\]

We say the two functions have the same asymptotic order, even though their values may differ greatly at a specific input size.

There are two commonly encountered simplification operations:

1. **Dropping a fixed positive multiplicative factor:** \(7n^2\) and \(n^2\) have the same asymptotic order.
2. **Dropping lower-order terms:** \(n^2+4n+20\) and \(n^2\) have the same asymptotic order.

Both must be understood in the limit of sufficiently large n and according to the specific notation being used.

## 2. Formal definitions of O, Ω, and Θ

To know precisely when simplification is allowed, let us start from the definitions.

In this section, n is a positive integer and functions are considered on a domain of sufficiently large n. For non-negative functions, we have the following definitions.

### 2.1. Big-O upper bound

We write:

\[
f(n)=O(g(n))
\]

if there exist two constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)
\]

for all \(n\ge n_0\).

Big-O states that f grows no faster than g up to a constant factor, starting from a sufficiently large threshold. It represents an asymptotic upper bound.

Example:

\[
3n+10=O(n)
\]

For n >= 1, we have 10 <= 10n, so:

\[
3n+10\le 13n
\]

One can choose c = 13 and n₀ = 1.

### 2.2. Big-Omega lower bound

We write:

\[
f(n)=\Omega(g(n))
\]

if there exist two constants \(c>0\) and \(n_0\) such that:

\[
0\le c\,g(n)\le f(n)
\]

for all \(n\ge n_0\).

Big-Omega states that f grows at least as fast as g, ignoring a fixed multiplicative factor.

Example:

\[
3n^2+5n+1=\Omega(n^2)
\]

For n >= 1, the remaining terms are non-negative, so:

\[
3n^2+5n+1\ge 3n^2
\]

We can choose c = 3 and n₀ = 1.

### 2.3. Big-Theta same order

We write:

\[
f(n)=\Theta(g(n))
\]

when there exist constants \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\]

for all \(n\ge n_0\).

Equivalently, f is both O(g) and Ω(g). This is a way of saying the two functions have the same asymptotic growth order.

Example:

\[
7n^2+4n+20=\Theta(n^2)
\]

For n >= 1:

\[
7n^2
\le
7n^2+4n+20
\]

and since n <= n², 1 <= n²:

\[
7n^2+4n+20
\le
7n^2+4n^2+20n^2
=31n^2
\]

Therefore, one can choose c₁ = 7, c₂ = 31, and n₀ = 1.

### 2.4. The three notations cannot be substituted arbitrarily

A function can have many Big-O upper bounds. For instance:

\[
n=O(n),\quad n=O(n^2),\quad n=O(n^3)
\]

All are true, but O(n) is the tighter upper bound among these choices. When wanting to describe the exact growth order, Θ is usually used:

\[
n=\Theta(n)
\]

One should not write \(n=\Theta(n^2)\), because n does not have a lower bound of the same order as n².

When saying "drop coefficients and lower-order terms", the conclusion is usually Θ of the dominant term, assuming the cost function is non-negative and that term actually survives after simplification.

## 3. Why can constant coefficients be dropped?

Consider the function:

\[
f(n)=c\,n^p
\]

with c > 0 and p fixed. We have:

\[
f(n)=\Theta(n^p)
\]

because both the upper bound and lower bound can be chosen as constant multiples of n^p.

Examples:

\[
1000n=\Theta(n)
\]

\[
0.001n^3=\Theta(n^3)
\]

\[
42=\Theta(1)
\]

A factor of 1000 or 0.001 can greatly affect actual running time, yet does not change the exponent of n in the asymptotic model.

### 3.1. Constants must be independent of n

The crucial condition is that c must be a constant independent of n.

If a coefficient is actually a parameter that changes with the input, we cannot automatically drop it. Example:

\[
T(n,m)=m n^2
\]

If m is fixed throughout the entire problem, m can be treated as a constant and Θ(n²) can be written in terms of n. However, if m also grows with n, it affects the overall order.

- If m = 5, then \(T(n,m)=\Theta(n^2)\).
- If m = n, then \(T(n,m)=\Theta(n^3)\).
- If m = n², then \(T(n,m)=\Theta(n^4)\).

Therefore, one must determine which parameters are held fixed before simplifying.

### 3.2. Additive constants and multiplicative constants

An additive constant like 20 in:

\[
n^2+20
\]

is a lower-order term than n². A multiplicative constant like 20 in:

\[
20n^2
\]

is the coefficient of the main term. Neither changes the \(\Theta(n^2)\) order, though the mathematical reasons differ slightly:

- The multiplicative factor is absorbed into the constants c₁, c₂ in the definition of Θ.
- The additive constant is bounded by a multiple of n² when n is sufficiently large.

### 3.3. Base of the logarithm

For two fixed bases a, b > 1:

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Since \(1/\log_b a\) is a positive constant:

\[
\log_a n=\Theta(\log_b n)
\]

Therefore, in asymptotic analysis one usually writes O(log n) or Θ(log n) without needing to specify the base, provided the base is a constant greater than 1.

If the base varies with n, this conclusion must not be applied as if the factor remained fixed.

## 4. Why can lower-order terms be dropped?

A function f is asymptotically of lower order than g if:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

Then we write:

\[
f(n)=o(g(n))
\]

The little-o notation expresses that f is asymptotically smaller than g: the ratio f/g approaches 0.

If:

\[
T(n)=g(n)+f(n)
\]

with g(n) positive and f(n) = o(g(n)), then:

\[
T(n)=\Theta(g(n))
\]

provided the sum is considered on a sufficiently large domain and no other component alters the conclusion.

Example:

\[
n=o(n^2)
\]

because:

\[
\lim_{n\to\infty}\frac{n}{n^2}
=
\lim_{n\to\infty}\frac{1}{n}
=0
\]

Similarly:

\[
1=o(n),\qquad
n^2=o(n^3),\qquad
n\log n=o(n^2)
\]

These relationships explain why a linear term can be dropped when the main term is quadratic.

### 4.1. Example with a polynomial

Consider:

\[
T(n)=4n^3+10n^2+100n+500
\]

Divide each term by n³:

\[
\frac{T(n)}{n^3}
=
4+\frac{10}{n}+\frac{100}{n^2}+\frac{500}{n^3}
\]

As n approaches infinity:

\[
\lim_{n\to\infty}\frac{T(n)}{n^3}=4
\]

The limit is a finite positive constant, so:

\[
T(n)=\Theta(n^3)
\]

The terms n², n, and the constant 500 all have ratios approaching 0 relative to n³.

### 4.2. Dominant term rule for polynomials

For a polynomial:

\[
P(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0
\]

if \(a_d\ne0\), then:

\[
P(n)\sim a_dn^d
\]

meaning the ratio of the two sides approaches 1 as n approaches infinity, after taking the exact leading term on the right-hand side.

In magnitude:

\[
|P(n)|=\Theta(n^d)
\]

If \(a_d>0\), P(n) is positive for sufficiently large n and:

\[
P(n)=\Theta(n^d)
\]

For a time function or operation count, P usually must be non-negative. If the leading coefficient is negative, the polynomial will eventually become negative, so it cannot be an actual operation count over the entire domain of sufficiently large n; the model or expression needs to be re-checked.

## 5. How to identify the dominant term

For common growth functions, the typical order when n is sufficiently large is:

\[
1
\prec
\log n
\prec
n^\alpha
\prec
n^\beta
\prec
n^\gamma
\prec
c^n
\prec
n!
\]

with \(0<\alpha<\beta<\gamma\) and fixed c > 1. The symbol \(\prec\) here indicates a slower growth rate in the sense that the ratio approaches 0.

Some commonly used relationships:

- \(\log n=o(n^\epsilon)\) for every constant \(\epsilon>0\).
- \(n^a=o(n^b)\) if a < b are fixed constants.
- \(n^k=o(c^n)\) for fixed k and c > 1.
- \(c^n=o(n!)\) for a positive fixed c.

### 5.1. Comparing two powers

Consider:

\[
f(n)=8n^4+100n^3
\]

The ratio of the cubic term to the quartic term is:

\[
\frac{100n^3}{8n^4}=\frac{12.5}{n}\to0
\]

Therefore:

\[
f(n)=\Theta(n^4)
\]

### 5.2. Comparing n log n with n squared

Consider:

\[
f(n)=3n^2+20n\log n
\]

We have:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0
\]

so:

\[
f(n)=\Theta(n^2)
\]

### 5.3. Comparing a polynomial with an exponential function

Consider:

\[
f(n)=n^5+2^n
\]

The exponential function \(2^n\) grows faster than every polynomial of fixed degree, so:

\[
f(n)=\Theta(2^n)
\]

This conclusion holds when n is sufficiently large. At small values of n, n⁵ can be larger than 2ⁿ; that does not change the asymptotic relationship.

## 6. Condition that must not be overlooked: algebraic cancellation

One cannot pick the highest-degree term in an unsimplified expression and automatically conclude it is the dominant term. Terms of the same degree can cancel each other out.

Example:

\[
f(n)=n^2-n^2+3n+1
\]

Looking term by term, we see two quadratic terms. However, they cancel completely:

\[
f(n)=3n+1
\]

Therefore:

\[
f(n)=\Theta(n)
\]

not Θ(n²).

Another example:

\[
g(n)=5n^3-2n^3+4n
\]

Combine terms of the same degree:

\[
g(n)=3n^3+4n
\]

so:

\[
g(n)=\Theta(n^3)
\]

The correct procedure is:

1. Expand the expression if needed.
2. Group terms of the same order.
3. Perform addition or coefficient cancellation.
4. Find the highest order that still has a non-zero coefficient.
5. Check the sign and non-negativity on the domain under consideration.
6. Only then drop lower-order terms.

### 6.1. Cancellation in the difference of two sums

Consider:

\[
\sum_{i=1}^{n}i^2-\sum_{i=1}^{n}i^2+n
\]

The two sums of squares cancel completely, leaving n. If one only picked the highest-order term of each sum without performing the subtraction, one would draw a false conclusion.

In algorithm analysis, operation counts are usually added and non-negative, so positive-negative cancellation rarely appears in direct counting models. However, when doing algebraic manipulations, taking the difference of two functions, or solving recurrences, checking for cancellation remains very important.

### 6.2. Leading coefficient equal to 0

In a polynomial expression, if the expected leading coefficient equals 0 after grouping, the actual degree is lower.

Example:

\[
P(n)=(a-2)n^4+5n^2
\]

- If a differs from 2, the leading degree is 4.
- If a = 2, the quartic term disappears and the expression leaves \(5n^2\), which has degree 2.

If a is a predetermined constant, cases can be analyzed separately. If a varies with n, the expression needs to be analyzed according to the relationship between a and n.

## 7. Large constants can matter in practice

Asymptotic notation ignores fixed coefficients and finite thresholds. This does not mean those coefficients are meaningless during implementation.

Consider two algorithms:

\[
T_A(n)=n^2
\]

\[
T_B(n)=1000n
\]

Algorithm A has order Θ(n²), while B has order Θ(n). In the long run, B grows slower. However, to know at what size B starts becoming faster than A, we solve:

\[
n^2=1000n
\]

For n > 0:

\[
n=1000
\]

- When n < 1000, \(n^2<1000n\), so the simple model predicts A has fewer operations.
- When n > 1000, \(n^2>1000n\), so B has fewer operations.
- At n = 1000, the two expressions are equal.

This example shows that coefficients can decide the choice at practical sizes even without changing the asymptotic order.

### 7.1. A sufficiently large threshold can be very large

Consider:

\[
T_1(n)=n^2
\]

\[
T_2(n)=10^6n
\]

Asymptotically, T₁ belongs to Θ(n²), T₂ belongs to Θ(n), so T₂ grows slower. However, the two expressions only switch order at n = 1,000,000.

An algorithm with a better asymptotic order might not yet be faster within the input range that the system actually processes. When needing to make an implementation choice, combine asymptotic analysis with real-world constants, data structures, caching, and measurement.

### 7.2. Constants in the model are not always small costs

An operation can be modeled as O(1), yet its actual time can be much larger than many other O(1) operations. For example, RAM access, integer division, memory allocation, and hash table lookup can all be described by constant bounds in an appropriate abstract model, yet their actual costs are not the same.

Therefore, dropping constants is a tool for comparing growth rates, not a prediction of exact running time.

## 8. When there are multiple input parameters

The rule for dropping constants applies only to parameters treated as fixed. If multiple parameters grow together, they must be kept in the expression or the relationship between them must be stated.

Consider:

\[
T(n,m)=n^2+nm+m^2
\]

One cannot simply write Θ(n²) without knowing how m relates to n.

Some cases:

- If m = O(n), then \(T(n,m)=\Theta(n^2)\).
- If m = n², then \(T(n,m)=\Theta(n^4)\).
- If n and m are independent, the two-variable expression should be kept or an appropriate equivalent form such as \(\Theta(n^2+nm+m^2)\) should be used.

### 8.1. When a parameter is truly fixed

If m is a constant, for example m = 10, then:

\[
T(n,m)=n^2+10n+100
\]

and:

\[
T(n,m)=\Theta(n^2)
\]

However, if m is provided from the input and can grow, m must not be absorbed into a constant.

### 8.2. Using constraints to simplify

If the problem states:

\[
1\le m\le n
\]

then:

\[
nm\le n^2,\qquad m^2\le n^2
\]

With non-negative terms:

\[
n^2+nm+m^2=\Theta(n^2)
\]

The condition m <= n is a valid basis for simplification. Without this condition, the conclusion can be wrong.

### 8.3. Total input size

In some problems, the input size is defined as the total number of elements n + m. Then one can set:

\[
N=n+m
\]

and analyze in terms of N. However, one needs to prove that the bound in terms of N is equivalent to the original expression on the domain under consideration. Renaming parameters does not automatically make independent parameters disappear.

## 9. Hidden constants in asymptotic notation

When writing:

\[
f(n)=O(g(n))
\]

we do not know the exact constant c and threshold n₀ from that notation. They exist by definition, but they can be large.

For example, a function can be O(n) even if it takes until n = one million to satisfy the bound \(f(n)\le 100n\). The bound is still asymptotically true, yet less useful for predicting performance on small inputs.

When comparing two algorithms, three layers of information need to be understood:

1. **Asymptotic order:** shows the long-term growth rate.
2. **Coefficients and threshold:** affect when the bound becomes useful.
3. **Cost model:** determines which operation is counted as one unit.

A good solution should state the asymptotic order for general comparison and additionally provide operation counts, coefficients, or measurement results when practical decisions require high precision.

## 10. Simplifying expressions in common situations

### 10.1. Sum of non-negative terms

If \(f_i(n)\ge0\) for all i, there are only finitely many terms, and the largest function among them is positive for sufficiently large n, then:

\[
\sum_{i=1}^{k}f_i(n)
=
\Theta\left(\max_i f_i(n)\right)
\]

when the functions and terms are considered on an appropriate domain and k is fixed.

Example:

\[
T(n)=n^3+5n^2+20n+100
\]

The largest term is n³, so:

\[
T(n)=\Theta(n^3)
\]

The non-negativity condition helps avoid cancellation among terms.

### 10.2. Sum whose number of terms depends on n

If the number of terms also grows with n, one cannot apply the "pick the largest term" rule without accounting for the number of additions.

Example:

\[
\underbrace{n+n+\cdots+n}_{n\text{ terms}}=n^2
\]

Each term has magnitude n, yet there are n terms. The sum grows to n².

This is precisely why nested loops must be expressed as sums: the inner iteration count changes or the number of additions grows with n.

### 10.3. Multiplication of functions

If:

\[
f(n)=\Theta(n^a),\qquad
g(n)=\Theta(n^b)
\]

with fixed a, b and non-negative functions, then:

\[
f(n)g(n)=\Theta(n^{a+b})
\]

Example:

\[
(3n^2+2n)(5n+1)=\Theta(n^3)
\]

The order can be determined by adding the exponents of the two dominant factors, after checking there is no unusual cancellation.

### 10.4. Division of functions

If:

\[
f(n)=\Theta(n^a),\qquad
g(n)=\Theta(n^b)
\]

and g(n) is positive on a sufficiently large domain, then:

\[
\frac{f(n)}{g(n)}=\Theta(n^{a-b})
\]

Example:

\[
\frac{n^3+2n}{4n^2+1}=\Theta(n)
\]

Because the numerator has degree 3 and the denominator has degree 2.

### 10.5. Functions with floor and ceiling

Floor or ceiling rounding usually does not change the order of a function that grows without bound.

Example:

\[
\lfloor n/2\rfloor=\Theta(n)
\]

and:

\[
\lceil\log_2 n\rceil=\Theta(\log n)
\]

However, when counting exact loop iterations, floor and ceiling still need to be kept until the iteration count is determined.

## 11. Cases where mechanical simplification is not allowed

There are several situations where one must pause and check before dropping constants or terms.

### 11.1. Input-dependent coefficient

\[
T(n)=n^2+n\cdot a(n)
\]

If a(n) = n³, the second term is n⁴ and dominates. a(n) cannot be treated as a constant.

### 11.2. Parameter that can be 0

\[
T(n,m)=mn^2+n
\]

If m is a positive constant, the term mn² dominates. But if m can be 0, or varies with n, the corresponding cases must be examined.

### 11.3. Canceling terms

\[
n^3-n^3+n^2=n^2
\]

Algebraic simplification must be done before choosing the order.

### 11.4. Non-non-negative function

\[
f(n)=n^2-n^3
\]

For sufficiently large n, f(n) is negative. Its absolute magnitude is Θ(n³), but f cannot be an operation count if operation counts must be non-negative. One must distinguish function magnitude analysis from the cost model.

### 11.5. Finite input domain

Asymptotic notation examines behavior as n approaches infinity. If n can only lie in a small finite domain, any asymptotic conclusion may have little practical meaning. In that case, values within the allowed domain should be compared directly.

### 11.6. Parameters constrained in a special way

If m = log n, m = n^0.1, or m = 2^n, the two-variable expression must be substituted with the given relationship before simplifying.

## 12. Procedure for simplifying a time function

When receiving a cost expression, follow this sequence:

1. Identify the input size variable and its domain bounds.
2. Note clearly which parameters are constants and which parameters can vary.
3. Expand or transform the expression to see the terms.
4. Group terms of the same order and perform algebraic cancellation.
5. Check whether the cost function is non-negative on a sufficiently large domain.
6. Identify the dominant term by comparing ratios or using known growth orders.
7. Drop fixed coefficients and lower-order terms when concluding Θ, or write O if only an upper bound is needed.
8. State clearly that the conclusion applies for sufficiently large n; if implementation decisions are needed, also consider real-world coefficients and thresholds.

A complete example:

\[
T(n)=12n^3+40n^2+500n+900
\]

- Variable n is the input size.
- The coefficients 12, 40, 500, and 900 are constants independent of n.
- There is no cancellation among terms.
- The function is non-negative for non-negative n.
- The highest-order term is 12n³.

Therefore:

\[
\boxed{T(n)=\Theta(n^3)}
\]

If only an upper bound is needed, we can also write \(T(n)=O(n^3)\). If wanting to accurately describe the growth order, Θ(n³) provides both an upper bound and a lower bound.

## 13. Common mistakes

1. **Dropping all constants even when they depend on n.** Only constants independent of input size can be absorbed.
2. **Confusing Big-O with Big-Theta.** O is an upper bound; Θ requires both an upper bound and a lower bound of the same order.
3. **Picking the highest-degree term before grouping.** Terms of the same degree can cancel.
4. **Assuming lower-order terms are always unimportant for all n.** They can be larger than the main term within practical input ranges.
5. **Dropping a varying parameter.** Independent variables must be kept or given constraint relations must be used.
6. **Not checking non-negativity of the cost function.** A polynomial with a negative leading coefficient cannot represent an operation count.
7. **Using the largest-term rule for sums whose number of terms grows with n.** The number of additions must also be counted.
8. **Treating constant coefficients as having no effect on practical performance.** They do not change the asymptotic order but can change the choice at finite sizes.
9. **Forgetting the sufficiently large n condition.** Asymptotic definitions allow a threshold n₀; the bound does not have to hold starting at n = 1.
10. **Using an asymptotic conclusion outside the assumed domain.** If the problem only specifies m <= n or n >= 2, state that condition clearly.

## 14. Self-check exercises

### Exercise 1: Dropping coefficients and lower-order terms

Simplify:

\[
T(n)=9n^2+12n+40
\]

**Answer:**

The coefficient 9 is a positive constant. The terms n and 40 have lower order than n². Therefore:

\[
T(n)=\Theta(n^2)
\]

### Exercise 2: Comparing n log n and n²

Simplify:

\[
T(n)=5n^2+100n\log n
\]

**Answer:**

Since:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0
\]

n log n is a lower-order term. Result:

\[
T(n)=\Theta(n^2)
\]

### Exercise 3: Detecting cancellation

Determine the order of:

\[
T(n)=4n^3-4n^3+7n^2+2n
\]

**Answer:**

The two cubic terms cancel. The expression leaves:

\[
T(n)=7n^2+2n
\]

Therefore:

\[
T(n)=\Theta(n^2)
\]

### Exercise 4: Non-fixed parameter

Given:

\[
T(n,m)=mn^2+3n
\]

If m = n, what is the time order in terms of n?

**Answer:**

Substitute m = n:

\[
T(n,n)=n^3+3n
\]

The n³ term dominates, so:

\[
T(n,n)=\Theta(n^3)
\]

m must not be treated as a constant because m varies with n.

### Exercise 5: Constraint between two parameters

Given:

\[
T(n,m)=n^2+nm+m^2
\]

with \(1\le m\le n\). Simplify in terms of n.

**Answer:**

Since m <= n, nm <= n² and m² <= n². On the other hand T(n,m) >= n². Therefore:

\[
n^2\le T(n,m)\le3n^2
\]

which implies:

\[
T(n,m)=\Theta(n^2)
\]

### Exercise 6: Upper bound or same order?

Which statements are true: \(n=O(n^2)\), \(n=\Omega(n^2)\), \(n=\Theta(n^2)\)?

**Answer:**

- \(n=O(n^2)\) is true because n does not grow faster than n².
- \(n=\Omega(n^2)\) is false because n is not at least a fixed positive multiple of n² when n is sufficiently large.
- \(n=\Theta(n^2)\) is false because it lacks a lower bound of the same order.

A tighter conclusion is:

\[
n=\Theta(n)
\]

### Exercise 7: Large coefficient and crossover threshold

Compare two functions \(T_A(n)=n^2\) and \(T_B(n)=500n\). Find the positive intersection point and explain which function has a better asymptotic order.

**Answer:**

Solve:

\[
n^2=500n
\]

for n > 0, we obtain n = 500. Before this threshold, the model has T_A smaller; after the threshold, T_B is smaller. Asymptotically, T_A belongs to Θ(n²), while T_B belongs to Θ(n), so T_B has a better growth order.

## 15. Conclusion on simplification conditions

Dropping constant coefficients and lower-order terms is a valid simplification in asymptotic analysis, provided the dropped coefficients are genuinely independent of input size, the variable domain is specified, and the expression has been algebraically simplified.

To conclude a cost function belongs to Θ(g(n)), one must prove it is bounded above and below by fixed positive multiples of g(n) when n is sufficiently large. When there are multiple parameters, varying parameters must be kept or given constraints must be used. When there is subtraction, cancellation must be checked before selecting the dominant term.

Asymptotic notation helps compare long-term growth rates. Coefficients, thresholds, and hardware characteristics can still determine performance at practical scales, so asymptotic conclusions should be combined with an appropriate cost model and measurement when making implementation decisions.
