# Bezout's identity and integer linear combinations

An integer linear combination of two integers `a` and `b` is an expression `ax + by`, where `x` and `y` are also integers. Bézout's identity states that if `a` and `b` are not both equal to 0, there always exist two integers `x`, `y` such that:

\[
\boxed{ax+by=\gcd(a,b).}
\]

This result indicates that the greatest common divisor is not just a number that divides both `a` and `b`; it can also be formed from `a` and `b` by a linear combination with integer coefficients. From there, we can describe all values that the expression `ax+by` can take, solve linear Diophantine equations, and find modular inverses. These are important tools in number theory and algorithms that work with integers.

## 1. Greatest common divisor

For two integers `a` and `b` not both equal to 0, the greatest common divisor `gcd(a,b)` is the largest positive integer that divides both `a` and `b`.

Example:

\[
\gcd(30,18)=6,
\]

because the positive common divisors of 30 and 18 are `1, 2, 3, 6`, among which 6 is the largest.

Some useful conventions:

- `gcd(a,b) = gcd(|a|,|b|)`, so the signs of the two numbers do not affect the gcd.
- `gcd(a,0)=|a|` for `a ≠ 0`.
- It is common to adopt the convention `gcd(0,0)=0` so that formulas about linear combinations remain consistent.

In this lesson, when using `d = gcd(a,b)` as a positive divisor and dividing by `d`, we assume `a,b` are not both equal to 0, so `d>0`.

## 2. Integer linear combinations

Let `a,b ∈ ℤ`. A number of the form:

\[
ax+by,\qquad x,y\in\mathbb{Z}
\]

is called an integer linear combination of `a` and `b`.

Example with `a=12`, `b=8`:

- `12·1 + 8·1 = 20`.
- `12·2 + 8·(-1) = 16`.
- `12·(-1) + 8·2 = 4`.

The coefficients can be positive, negative, or 0. The condition that the coefficients are integers is crucial: if real coefficients were allowed, we could generate many more values and the conclusion about gcd would no longer hold in this form.

The set of all integer linear combinations of `a,b` is:

\[
L(a,b)=\{ax+by\mid x,y\in\mathbb{Z}\}.
\]

Bézout's identity states that `gcd(a,b)` always belongs to the set `L(a,b)` when `a,b` are not both 0.

## 3. Bézout's identity

**Bézout's Theorem:** For any `a,b ∈ ℤ` not both equal to 0, there exist `x,y ∈ ℤ` such that:

\[
\boxed{ax+by=d,\qquad d=\gcd(a,b).}
\]

Two such integers `x,y` are called Bézout coefficients of `a,b`. They are not necessarily unique.

Example:

\[
30(-1)+18(2)=-30+36=6.
\]

Since `gcd(30,18)=6`, we have:

\[
30(-1)+18(2)=\gcd(30,18).
\]

One pair of Bézout coefficients is `x=-1`, `y=2`.

With `a=0`, `b=15`, we have `gcd(0,15)=15` and the identity `0·0 + 15·1 = 15`. The case where one number is 0 is still covered by the theorem.

## 4. Why does gcd divide every linear combination?

Let `d = gcd(a,b)`. By definition, `d | a` and `d | b`. Hence there exist `r,s ∈ ℤ` such that:

\[
a=dr,\qquad b=ds.
\]

For all `x,y ∈ ℤ`:

\[
ax+by=drx+dsy=d(rx+sy).
\]

Since `rx+sy` is an integer, `d` divides `ax+by`:

\[
\boxed{d\mid(ax+by)\quad\text{for all }x,y\in\mathbb{Z}.}
\]

For example, every number of the form `30x+18y` is divisible by 6. Therefore, it is impossible to produce 1 by an integer linear combination of 30 and 18. Conversely, Bézout's identity guarantees that 6 itself can be produced.

## 5. Proof of existence of Bézout coefficients

We can prove the theorem using the well-ordering principle for positive integers.

Suppose `a,b` are not both equal to 0. Consider the set of positive linear combinations:

\[
L^+=\{ax+by\mid x,y\in\mathbb{Z},\ ax+by>0\}.
\]

This set is non-empty: if `a ≠ 0`, we can choose the sign of `x` so that `ax=|a|>0`; if `a=0`, then `b ≠ 0` and we can choose the sign of `y` so that `by=|b|>0`.

By the well-ordering principle, `L⁺` has a smallest element. Call that element `d`, so there exist `x₀,y₀ ∈ ℤ` such that:

\[
d=ax_0+by_0,\qquad d>0.
\]

**Step 1: Prove `d | a`.** By the division algorithm, there exist `q,r ∈ ℤ` such that:

\[
a=qd+r,\qquad 0\le r<d.
\]

Substitute `d=ax₀+by₀`:

\[
\begin{aligned}
r&=a-qd\\
 &=a-q(ax_0+by_0)\\
 &=a(1-qx_0)+b(-qy_0).
\end{aligned}
\]

Thus `r` is also an integer linear combination of `a,b`. If `r>0`, we would have `r∈L⁺` and `r<d`, contradicting `d` being the smallest positive element. Therefore `r=0`, which implies `a=qd`, i.e., `d | a`.

**Step 2: Prove `d | b`.** Perform a similar division with remainder for `b`:

\[
b=q'd+r',\qquad 0\le r'<d.
\]

Since `r'=b-q'd` is also an integer linear combination of `a,b`, the minimality of `d` forces `r'=0`. Therefore `d | b`.

**Step 3: Prove `d` is the gcd.** We already know `d` is a positive common divisor of `a,b`, so `d ≤ gcd(a,b)`. On the other hand, every common divisor `c` of `a,b` divides every linear combination `ax+by`, and in particular divides `d=ax₀+by₀`. Therefore `c | d`, so every positive common divisor is at most `d`. Hence:

\[
d=\gcd(a,b).
\]

Since `d=ax₀+by₀`, we have Bézout's identity.

## 6. The set of all linear combinations equals the multiples of gcd

Bézout's theorem and the divisibility property from the previous section give a stronger result:

\[
\boxed{
L(a,b)=\{ax+by\mid x,y\in\mathbb{Z}\}
=d\mathbb{Z},\quad d=\gcd(a,b).
}
\]

Here `dℤ = {dk | k ∈ ℤ}` is the set of all integer multiples of `d`.

**Two-way proof:**

- Because `d` divides every linear combination, `L(a,b) ⊆ dℤ`.
- By Bézout, there exist `x₀,y₀` such that `ax₀+by₀=d`. For every `k∈ℤ`:

  \[
  kd=a(kx_0)+b(ky_0),
  \]

  so every multiple of `d` belongs to `L(a,b)`. Therefore `dℤ ⊆ L(a,b)`.

The two sets are equal.

If `a=b=0`, every combination `ax+by` equals 0; under the convention `gcd(0,0)=0`, we still have `L(0,0)={0}=0ℤ`.

**Corollary:** an integer `c` can be represented in the form `ax+by` if and only if:

\[
\boxed{\gcd(a,b)\mid c.}
\]

For example, since `gcd(30,18)=6`, the equation `30x+18y=c` has an integer solution if and only if `c` is a multiple of 6.

## 7. Euclidean algorithm and extended Euclidean algorithm

The Euclidean algorithm computes gcd based on the property:

\[
\gcd(a,b)=\gcd(b,a-qb)
\]

for any integer `q`. Choosing `q` as the quotient in division with remainder gives:

\[
\boxed{\gcd(a,b)=\gcd(b,a\bmod b)}
\]

for `b ≠ 0`, and the way the remainder is taken does not affect the gcd. Repeat until the remainder equals 0; the last non-zero number is the positive gcd of the two initial values (after normalizing signs).

**Extended Euclid** adds finding coefficients `x,y` such that `ax+by=gcd(a,b)`. The idea is to compute the gcd by successive divisions, then back-substitute the equations to express the gcd as a linear combination of the two initial numbers.

### Example: finding the gcd and Bézout coefficients of 252 and 198

Perform successive divisions:

\[
\begin{aligned}
252&=1\cdot198+54,\\
198&=3\cdot54+36,\\
54&=1\cdot36+18,\\
36&=2\cdot18+0.
\end{aligned}
\]

The last non-zero remainder is 18, so `gcd(252,198)=18`.

Back-substitute:

\[
\begin{aligned}
18&=54-36\\
 &=54-(198-3\cdot54)\\
 &=4\cdot54-198\\
 &=4(252-198)-198\\
 &=4\cdot252-5\cdot198.
\end{aligned}
\]

Thus one pair of Bézout coefficients is `x=4`, `y=-5`:

\[
252(4)+198(-5)=1008-990=18.
\]

## 8. Recursive form of extended Euclid

For non-negative `a,b` not both equal to 0, we can define a recursive function returning the tuple `(g,x,y)` satisfying `ax+by=g`:

```text
extendedGcd(a, b):
    if b == 0:
        return (a, 1, 0)

    (g, x1, y1) = extendedGcd(b, a mod b)
    x = y1
    y = x1 - floor(a / b) * y1
    return (g, x, y)
```

In the recursive step, we have:

\[
g=bx_1+(a\bmod b)y_1.
\]

Since `a mod b = a - floor(a/b)·b`, we have:

\[
\begin{aligned}
g&=bx_1+(a-\lfloor a/b\rfloor b)y_1\\
 &=a y_1+b(x_1-\lfloor a/b\rfloor y_1).
\end{aligned}
\]

Hence we set `x=y₁` and `y=x₁-floor(a/b)·y₁` to obtain `ax+by=g`.

The pseudocode above assumes `a,b ≥ 0`. For signed integers, one can run the algorithm on `|a|,|b|`, then negate the corresponding coefficients to ensure the identity uses the original `a,b`. The case `a=b=0` should be handled separately.

## 9. Bézout coefficients are not necessarily unique

If `(x₀,y₀)` is a pair of coefficients satisfying:

\[
ax_0+by_0=d,
\]

then for every `t∈ℤ`, the pair:

\[
\boxed{
x=x_0+\frac{b}{d}t,\qquad
y=y_0-\frac{a}{d}t
}
\]

also satisfies the identity, with `d=gcd(a,b)>0`.

Indeed:

\[
\begin{aligned}
ax+by
&=a\left(x_0+\frac bd t\right)
 +b\left(y_0-\frac ad t\right)\\
&=ax_0+by_0+\frac{ab}{d}t-\frac{ab}{d}t\\
&=d.
\end{aligned}
\]

Conversely, every integer solution of `ax+by=d` has the form above. The idea is to take the difference with a particular solution, then use `gcd(a/d,b/d)=1` to deduce that the offsets must be corresponding multiples of `b/d` and `a/d`.

For example, with `30x+18y=6`, one solution is `(-1,2)` and `d=6`. All integer solutions have the form:

\[
x=-1+3t,\qquad y=2-5t,\qquad t\in\mathbb{Z}.
\]

Choosing `t=1` gives `(x,y)=(2,-3)`, and `30·2+18·(-3)=6`.

## 10. Linear Diophantine equations

The equation:

\[
ax+by=c,\qquad a,b,c\in\mathbb{Z}
\]

is called a linear Diophantine equation in two unknowns `x,y`.

If `a,b` are not both equal to 0 and `d=gcd(a,b)`, the equation has an integer solution if and only if:

\[
\boxed{d\mid c.}
\]

**Necessary condition:** if `ax+by=c`, since `d` divides every linear combination of `a,b`, we have `d|c`.

**Sufficient condition:** if `d|c`, set `c=kd`. From Bézout we have `ax₀+by₀=d`. Multiply both sides by `k`:

\[
a(kx_0)+b(ky_0)=kd=c.
\]

Thus an integer solution exists.

### Example with solutions

Solve:

\[
26x+15y=1.
\]

Euclidean algorithm:

\[
\begin{aligned}
26&=1\cdot15+11,\\
15&=1\cdot11+4,\\
11&=2\cdot4+3,\\
4&=1\cdot3+1.
\end{aligned}
\]

Back-substitution:

\[
\begin{aligned}
1&=4-3\\
 &=4-(11-2\cdot4)\\
 &=3\cdot4-11\\
 &=3(15-11)-11\\
 &=3\cdot15-4(26-15)\\
 &=-4\cdot26+7\cdot15.
\end{aligned}
\]

A particular solution is `x₀=-4`, `y₀=7`. Since `d=1`, all solutions have the form:

\[
x=-4+15t,\qquad y=7-26t,\qquad t\in\mathbb{Z}.
\]

### Example with no solutions

The equation:

\[
18x+30y=7
\]

has no integer solution because `gcd(18,30)=6` but `6` does not divide `7`.

### Case where both coefficients equal 0

If `a=b=0`, the equation becomes `0=c`:

- If `c=0`, every pair of integers `(x,y)` is a solution.
- If `c≠0`, the equation has no solution.

This case needs to be separated because the parametric formula uses `d` in the denominator and assumes `d>0`.

## 11. Application: finding modular inverses

Given an integer `a` and a positive modulus `m>1`. A modular inverse of `a` is an integer `x` satisfying:

\[
ax\equiv1\pmod m.
\]

A modular inverse exists if and only if:

\[
\boxed{\gcd(a,m)=1.}
\]

If `gcd(a,m)=1`, by Bézout there exist `x,y` such that:

\[
ax+my=1.
\]

Taking both sides modulo `m`, we get `ax ≡ 1 (mod m)`. Conversely, if there is `x` satisfying `ax ≡ 1 (mod m)`, then `ax-1` is divisible by `m`, so there exists `y` such that `ax+my=1` (flipping the sign of the coefficient of `m` if needed). Every common divisor of `a,m` must then divide 1, so the gcd equals 1.

**Example:** find the inverse of 15 modulo 26. From the back-substitution in the previous section:

\[
1=-4\cdot26+7\cdot15.
\]

It follows that:

\[
15\cdot7\equiv1\pmod{26}.
\]

Thus the inverse of 15 modulo 26 is 7. We check `15·7=105=4·26+1`.

This application is important in modular arithmetic, public-key cryptography, and computational algorithms over finite fields. Not every non-zero element modulo a composite number has an inverse; the exact condition is that the element must be coprime to the modulus.

## 12. Application: solving linear congruences

The congruence:

\[
ax\equiv c\pmod m
\]

is equivalent to the existence of an integer `y` such that:

\[
ax-my=c.
\]

This is a linear Diophantine equation. Therefore, the congruence has a solution if and only if:

\[
\boxed{\gcd(a,m)\mid c.}
\]

Example:

\[
6x\equiv8\pmod{14}.
\]

We have `gcd(6,14)=2` and `2|8`, so solutions exist. Dividing both the coefficient and the right-hand side by 2:

\[
3x\equiv4\pmod7.
\]

Since `3·5=15≡1 (mod 7)`, multiply both sides by 5:

\[
x\equiv20\equiv6\pmod7.
\]

Hence the solutions modulo 14 are:

\[
x\equiv6\quad\text{or}\quad x\equiv13\pmod{14}.
\]

In general, if `d=gcd(a,m)` divides `c`, the congruence has exactly `d` incongruent solutions modulo `m`. We can reduce to the modulus `m/d`, solve for one solution modulo `m/d`, and then obtain `d` solution classes modulo `m`.

## 13. Complexity of the extended Euclidean algorithm

The Euclidean algorithm rapidly reduces the size of the numbers through each division with remainder. The number of division steps is `O(log min(|a|,|b|))` when both are non-zero; the worst case occurs with consecutive pairs of Fibonacci numbers.

Extended Euclid performs an additional constant amount of work at each step to update the Bézout coefficients, so the number of recursive steps still has the same order `O(log min(|a|,|b|))` divisions.

When analyzing execution time on large integers, one must distinguish the number of steps from the cost of each division. If the numbers have `n` bits, big-integer division does not necessarily have constant cost; the total bit time depends on the big-integer arithmetic algorithm used. Nevertheless, extended Euclid remains an efficient method to compute gcd and Bézout coefficients compared to testing divisors sequentially.

## 14. Key properties to remember

With `d=gcd(a,b)`:

1. `d` divides every linear combination `ax+by` with `x,y∈ℤ`.
2. There is at least one linear combination equal to `d`: there exist `x₀,y₀` such that `ax₀+by₀=d`.
3. The set of all linear combinations is `dℤ`.
4. The equation `ax+by=c` has an integer solution if and only if `d|c` (except the case `a=b=0` which is examined separately according to `c`).
5. `a` has an inverse modulo `m` if and only if `gcd(a,m)=1`.
6. Bézout coefficients are not necessarily unique; when `d>0`, every solution of `ax+by=d` has the parametric form stated above.

## 15. Common mistakes

**Assuming the gcd is always one of the two initial numbers.** For example `gcd(30,18)=6`, which differs from both 30 and 18. Bézout's identity expresses the gcd as a linear combination, without requiring the gcd to equal an operand.

**Restricting coefficients to natural numbers.** Bézout coefficients can be negative. For `30` and `18`, one representation is `6=30(-1)+18(2)`.

**Confusing "gcd divides every combination" with "every combination equals gcd".** Every combination is a multiple of the gcd; only certain choices of coefficients produce the gcd itself.

**Forgetting the divisibility condition in Diophantine equations.** The equation `ax+by=c` does not always have integer solutions. The necessary and sufficient condition is that `gcd(a,b)` divides `c`, when `a,b` are not both equal to 0.

**Looking for a modular inverse when the gcd is not 1.** If `gcd(a,m)>1`, there is no number `x` that makes `ax≡1 (mod m)`.

**Not normalizing signs.** The GCD is taken to be non-negative. When running Euclid on negative numbers, one should process absolute values and then adjust the signs of the Bézout coefficients.

**Ignoring the `(0,0)` case.** One must not divide by `gcd(0,0)` in the parametric solution formula. The equation `0x+0y=c` needs to be examined separately.

## 16. Procedure for solving problems using Bézout

When encountering a problem about linear combinations or congruences, follow these steps:

1. Identify the integer coefficients `a,b` and the quantity to represent `c`.
2. Compute `d=gcd(a,b)` using the Euclidean algorithm.
3. Check the condition `d|c` if solving `ax+by=c`.
4. Run extended Euclid to find `x₀,y₀` such that `ax₀+by₀=d`.
5. If representing `c`, multiply the Bézout solution by `c/d` to obtain a particular solution.
6. If all solutions are needed, use the parametric formula with `t∈ℤ`.
7. If the problem is a congruence or modular inverse, convert to a Diophantine equation and check the gcd.
8. Substitute the result back into the original equation to verify signs, coefficients, and modulus.

## 17. Self-check

1. For `a=30`, `b=18`, find `gcd(a,b)` and a pair of Bézout coefficients.
2. Why is every number of the form `30x+18y` divisible by 6?
3. What is the set of all values `30x+18y` with `x,y∈ℤ`?
4. Does the equation `14x+21y=5` have an integer solution? Explain.
5. Find an inverse of 7 modulo 26.
6. Does the congruence `6x≡8 (mod 14)` have a solution? State the solutions modulo 14.
7. Why are Bézout coefficients not necessarily unique?
8. If `a=b=0`, in what cases does the equation `ax+by=c` have solutions?

**Suggested answers:**

1. `gcd(30,18)=6` and `6=30(-1)+18(2)`.
2. Because 6 divides both 30 and 18, it divides every integer linear combination of them.
3. `6ℤ`, i.e., the set of all integer multiples of 6.
4. No, because `gcd(14,21)=7` but `7` does not divide `5`.
5. `15`, because `7·15=105=4·26+1`, so `7·15≡1 (mod 26)`.
6. Yes, because `gcd(6,14)=2` divides 8. The solutions are `x≡6` or `x≡13 (mod 14)`.
7. If there is one solution, adding multiples according to `x=x₀+(b/d)t`, `y=y₀-(a/d)t` still produces solutions.
8. If `c=0`, every pair `(x,y)` is a solution; if `c≠0`, there is no solution.

## Conclusion

Bézout's identity states that the gcd of two integers not both equal to 0 is always an integer linear combination of them. Combined with the fact that the gcd divides every combination, we obtain that the entire set of values `ax+by` is precisely `gcd(a,b)ℤ`. This result gives the necessary and sufficient condition for a linear Diophantine equation to have solutions, while also explaining the existence condition for modular inverses and solutions to linear congruences. The extended Euclidean algorithm computes both the gcd and Bézout coefficients in a logarithmic number of steps, serving as an essential tool in algorithmic number theory and many cryptographic applications.
