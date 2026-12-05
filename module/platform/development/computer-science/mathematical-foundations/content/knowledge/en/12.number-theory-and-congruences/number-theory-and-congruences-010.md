# Modular inverses and existence conditions

In **Computer Science Mathematical Foundations**, modular arithmetic helps represent computations on periodic values and finite number domains. An important operation is the **modular inverse**: finding a number that, when multiplied by a given number, produces a result congruent to 1. Modular inverses are the basis for performing division in modular arithmetic, solving linear congruences, and building certain cryptographic algorithms.

Not every number has a modular inverse. The deciding condition is the greatest common divisor: a number \(a\) has an inverse modulo \(n\) if and only if \(\gcd(a,n)=1\). This lesson explains the definition and proves this condition, presents how to compute it using the extended Euclidean algorithm, and then extends to the linear congruence equation \(ax\equiv b\pmod n\).

## 1. Review of modular congruence

For integers \(a,b\) and a positive integer \(n\geq2\), we say \(a\) **is congruent to** \(b\) modulo \(n\), denoted:

\[
a\equiv b\pmod n,
\]

if \(n\) divides the difference \(a-b\), that is:

\[
n\mid(a-b).
\]

Example:

\[
17\equiv 5\pmod{12}
\]

because \(17-5=12\) is divisible by 12.

Two numbers congruent modulo \(n\) have the same remainder when divided by \(n\). Therefore, in computations modulo 7, we can replace 17 with 3 because \(17\equiv3\pmod7\).

Addition and multiplication preserve congruence:

\[
a\equiv b\pmod n,\quad c\equiv d\pmod n
\]

then:

\[
a+c\equiv b+d\pmod n,
\]

\[
ac\equiv bd\pmod n.
\]

Hence, we can reduce numbers to their remainders before computing to keep values small.

## 2. Definition of modular inverse

An integer \(x\) is called a **modular inverse modulo \(n\)** of \(a\) if:

\[
ax\equiv1\pmod n.
\]

When it exists, the inverse is commonly denoted \(a^{-1}\pmod n\). This notation denotes a congruence class modulo \(n\), not necessarily a single integer. We usually choose the canonical representative in the range \(0\) to \(n-1\).

For example, find the inverse of 3 modulo 7. We need a number \(x\) such that:

\[
3x\equiv1\pmod7.
\]

Try \(x=5\):

\[
3\cdot5=15\equiv1\pmod7.
\]

Therefore:

\[
3^{-1}\equiv5\pmod7.
\]

We can check by multiplication: \(15=2\cdot7+1\).

### A modular inverse is not an ordinary reciprocal

In the real numbers, the reciprocal of \(a\ne0\) is \(1/a\). Modulo \(n\), we need an integer \(x\) such that the product \(ax\) leaves remainder 1 when divided by \(n\). Therefore one cannot take \(1/a\) and treat it as automatically being a modular inverse.

For example, the inverse of 3 modulo 7 is 5, because \(3\cdot5\equiv1\pmod7\). The result is determined by the congruence relation, not real-number division.

## 3. Existence condition: coprimality

**Theorem.** For \(n\geq2\), an integer \(a\) has an inverse modulo \(n\) if and only if:

\[
\gcd(a,n)=1.
\]

Two numbers with greatest common divisor equal to 1 are called **coprime**.

### Necessity: if an inverse exists, then gcd equals 1

Suppose \(x\) is an inverse of \(a\) modulo \(n\). By definition:

\[
ax\equiv1\pmod n.
\]

Therefore there exists an integer \(k\) such that:

\[
ax-kn=1.
\]

Every common divisor of \(a\) and \(n\) must divide the left-hand side \(ax-kn\), so it must divide 1. Hence the greatest common divisor can only be 1:

\[
\gcd(a,n)=1.
\]

### Sufficiency: if gcd equals 1, then an inverse exists

Suppose:

\[
\gcd(a,n)=1.
\]

By **Bézout's identity**, there exist two integers \(u,v\) such that:

\[
au+nv=1.
\]

Taking both sides modulo \(n\), the term \(nv\) is congruent to 0, so:

\[
au\equiv1\pmod n.
\]

Thus \(u\) is an inverse modulo \(n\) of \(a\). Sufficiency is proved.

Combining both directions, we conclude: a modular inverse exists precisely when \(a\) and \(n\) are coprime.

### Examples with and without an inverse

- \(a=8,n=15\): \(\gcd(8,15)=1\), so 8 has an inverse modulo 15.
- \(a=6,n=15\): \(\gcd(6,15)=3\), so 6 has no inverse modulo 15.
- \(a=0,n=7\): \(\gcd(0,7)=7\), so 0 has no inverse modulo 7.

Decision diagram:

```mermaid
flowchart TD
    A["Cho a và n, n >= 2"] --> B["Tính d = gcd(a, n)"]
    B --> C{"d = 1?"}
    C -->|Có| D["Nghịch đảo tồn tại"]
    C -->|Không| E["Không có nghịch đảo modulo n"]
    D --> F["Dùng Euclid mở rộng để tìm hệ số"]
```

## 4. The inverse is unique modulo n

If \(a\) has an inverse modulo \(n\), then that inverse is unique modulo \(n\).

Suppose \(u\) and \(v\) are both inverses:

\[
au\equiv1\pmod n,\qquad av\equiv1\pmod n.
\]

Multiply the first congruence by \(v\), we get:

\[
auv\equiv v\pmod n.
\]

Since \(av\equiv1\pmod n\), the left-hand side is congruent to \(u\), so:

\[
u\equiv v\pmod n.
\]

Thus, there can be many integers representing the inverse, but all belong to the same congruence class. In the range \(0,\ldots,n-1\), there is exactly one representative.

For example, 5, 12, and 19 are all inverses of 3 modulo 7 because they are congruent to each other modulo 7. The canonical representative is 5.

## 5. Finding an inverse by testing remainders

For small moduli, one can test the numbers \(x=0,1,\ldots,n-1\) one by one and check:

\[
ax\bmod n=1.
\]

Example, find the inverse of 8 modulo 15:

| \(x\) | \(8x\) | Remainder modulo 15 |
|---:|---:|---:|
| 1 | 8 | 8 |
| 2 | 16 | 1 |

We find:

\[
8^{-1}\equiv2\pmod{15}.
\]

Direct trial is easy to understand but can take up to \(O(n)\) trials. For large moduli, the extended Euclidean algorithm is much more efficient.

## 6. Extended Euclidean algorithm

The Euclidean algorithm computes the greatest common divisor using divisions with remainder:

\[
a=bq+r,\qquad 0\leq r<b.
\]

Repeat on the pair \((b,r)\) until the remainder is 0. The **extended Euclidean** algorithm also finds coefficients \(u,v\) such that:

\[
au+nv=\gcd(a,n).
\]

If the gcd equals 1, the coefficient \(u\) is the inverse of \(a\) modulo \(n\).

### Example: finding the inverse of 17 modulo 43

Perform the divisions:

\[
43=2\cdot17+9,
\]

\[
17=1\cdot9+8,
\]

\[
9=1\cdot8+1.
\]

The last non-zero remainder is 1, so \(\gcd(17,43)=1\). We back-substitute:

\[
1=9-8,
\]

\[
8=17-9,
\]

which gives:

\[
1=9-(17-9)=2\cdot9-17.
\]

Substitute \(9=43-2\cdot17\):

\[
1=2(43-2\cdot17)-17
=2\cdot43-5\cdot17.
\]

Therefore:

\[
(-5)\cdot17\equiv1\pmod{43}.
\]

Since \(-5\equiv38\pmod{43}\), the canonical inverse is:

\[
17^{-1}\equiv38\pmod{43}.
\]

Check:

\[
17\cdot38=646=15\cdot43+1.
\]

### Shorter example: inverse of 7 modulo 50

We have:

\[
50=7\cdot7+1,
\]

so:

\[
1=50-7\cdot7.
\]

Take modulo 50:

\[
-7\cdot7\equiv1\pmod{50}.
\]

Since \(-7\equiv43\pmod{50}\), we get:

\[
7^{-1}\equiv43\pmod{50}.
\]

## 7. Why is extended Euclid efficient?

The Euclidean algorithm rapidly reduces the size of the numbers through each division with remainder. The number of steps grows logarithmically with the inputs; the exact bit complexity also depends on the cost of big-integer operations.

Compared to testing each remainder, extended Euclid is noticeably more efficient when the modulus has hundreds or thousands of bits. This is why it is used in arithmetic libraries and cryptographic algorithms.

Importantly, the algorithm returns both the gcd and Bézout coefficients. If the gcd is not 1, we know immediately that the inverse does not exist; there is no need to continue searching for a putative inverse element.

## 8. Computing inverses using modular exponentiation

Besides extended Euclid, Euler's theorem gives another way to express the inverse. If:

\[
\gcd(a,n)=1,
\]

then:

\[
a^{\varphi(n)}\equiv1\pmod n,
\]

where \(\varphi(n)\) is Euler's totient function, counting the remainders from 1 to \(n\) that are coprime to \(n\).

From this:

\[
a\cdot a^{\varphi(n)-1}\equiv1\pmod n.
\]

Therefore:

\[
a^{-1}\equiv a^{\varphi(n)-1}\pmod n.
\]

If \(n=p\) is prime and \(a\not\equiv0\pmod p\), Fermat's little theorem gives:

\[
a^{p-1}\equiv1\pmod p,
\]

so:

\[
a^{-1}\equiv a^{p-2}\pmod p.
\]

Modular exponentiation can be computed using binary exponentiation, avoiding creating huge powers. However, Euler's formula requires knowing \(\varphi(n)\), which usually requires information about the factorization of \(n\); extended Euclid is a more direct general method for finding the inverse when \(a,n\) are given.

## 9. Solving linear congruence equations

Modular inverses help solve the equation:

\[
ax\equiv b\pmod n.
\]

If \(\gcd(a,n)=1\), multiply both sides by the inverse of \(a\):

\[
a^{-1}ax\equiv a^{-1}b\pmod n.
\]

Since \(a^{-1}a\equiv1\pmod n\), we obtain the unique solution modulo \(n\):

\[
x\equiv a^{-1}b\pmod n.
\]

For example, solve:

\[
3x\equiv4\pmod7.
\]

We already know \(3^{-1}\equiv5\pmod7\). Multiply both sides by 5:

\[
x\equiv5\cdot4=20\equiv6\pmod7.
\]

Check \(3\cdot6=18\equiv4\pmod7\).

## 10. Existence condition for solutions of a linear congruence

Not every equation \(ax\equiv b\pmod n\) has a solution. Set:

\[
d=\gcd(a,n).
\]

**Theorem.** The equation:

\[
ax\equiv b\pmod n
\]

has a solution if and only if:

\[
d\mid b.
\]

If solutions exist and \(d<n\), the equation has exactly \(d\) incongruent solutions modulo \(n\). If \(d=n\), the equation is equivalent to \(0\equiv b\pmod n\): when \(b\equiv0\pmod n\), every congruence class of \(x\) is a solution; otherwise there is no solution.

### Proof of necessity

If \(x\) is a solution, there exists an integer \(k\) such that:

\[
ax-b=kn.
\]

Since \(d\) divides \(a\) and \(n\), \(d\) divides \(ax-kn=b\). Therefore:

\[
d\mid b.
\]

### Proof of sufficiency and how to find solutions

Suppose \(d\mid b\). Set:

\[
a=da',\qquad b=db',\qquad n=dn'.
\]

Dividing the equation \(ax-b=kn\) by \(d\), we obtain the equivalent congruence:

\[
a'x\equiv b'\pmod{n'}.
\]

By the choice \(d=\gcd(a,n)\), we have:

\[
\gcd(a',n')=1.
\]

If \(n'>1\), \(a'\) has an inverse modulo \(n'\), so the reduced equation has a unique solution \(x_0\) modulo \(n'\):

\[
x_0\equiv(a')^{-1}b'\pmod{n'}.
\]

The solutions modulo \(n\) are:

\[
x=x_0+t n',\qquad t=0,1,\ldots,d-1.
\]

They are incongruent modulo \(n\), and there are exactly \(d\) solutions. The case \(n'=1\), i.e., \(d=n\), is handled separately as stated above: if \(b\) is divisible by \(n\), every \(x\) is a solution.

### Example with multiple solutions: \(14x\equiv30\pmod{100}\)

We compute:

\[
d=\gcd(14,100)=2.
\]

Since \(2\mid30\), the equation has solutions. Divide all three coefficients by 2:

\[
7x\equiv15\pmod{50}.
\]

We have:

\[
50=7\cdot7+1
\quad\Rightarrow\quad
7^{-1}\equiv-7\equiv43\pmod{50}.
\]

Therefore:

\[
x\equiv43\cdot15=645\equiv45\pmod{50}.
\]

The distinct solutions modulo 100 are:

\[
x=45+50t,\quad t=0,1.
\]

Thus the two solutions are:

\[
x\equiv45\pmod{100}
\quad\text{or}\quad
x\equiv95\pmod{100}.
\]

Check:

\[
14\cdot45=630\equiv30\pmod{100},
\]

\[
14\cdot95=1330\equiv30\pmod{100}.
\]

### Example with no solution: \(6x\equiv5\pmod{15}\)

We have:

\[
d=\gcd(6,15)=3.
\]

However \(3\) does not divide \(5\), so the existence condition is not satisfied. The equation has no solution modulo 15.

## 11. Implementation in Python

The following code uses extended Euclid to find modular inverses and solve linear congruences. The function returns a list of solution representatives in the range from 0 to \(n-1\).

```python
from math import gcd


def extended_gcd(a, b):
    """Return (g, x, y) such that a*x + b*y == g == gcd(a, b)."""
    if b == 0:
        return a, 1, 0

    g, x1, y1 = extended_gcd(b, a % b)
    return g, y1, x1 - (a // b) * y1


def inverse_mod(a, n):
    """Return the inverse of a modulo n, or raise ValueError."""
    if n < 2:
        raise ValueError("Modulus must be at least 2")

    a %= n
    g, x, _ = extended_gcd(a, n)

    if g != 1:
        raise ValueError("Inverse does not exist")

    return x % n


def solve_linear_congruence(a, b, n):
    """Return all solutions x in range(n) to a*x == b (mod n)."""
    if n < 2:
        raise ValueError("Modulus must be at least 2")

    d = gcd(a, n)
    if b % d != 0:
        return []

    if d == n:
        return list(range(n))

    a1 = a // d
    b1 = b // d
    n1 = n // d

    x0 = (inverse_mod(a1, n1) * b1) % n1
    return [x0 + t * n1 for t in range(d)]


assert inverse_mod(3, 7) == 5
assert inverse_mod(17, 43) == 38
assert solve_linear_congruence(14, 30, 100) == [45, 95]
assert solve_linear_congruence(6, 5, 15) == []
```

The extended_gcd function returns the gcd and two Bézout coefficients. The inverse_mod function returns a result only when gcd equals 1. The solve_linear_congruence function first checks the divisibility condition, then reduces the equation and lists all distinct solutions modulo \(n\).

## 12. Applications in computer science

### Division in modular arithmetic

Modulo \(n\), the expression \(b/a\pmod n\) only makes sense in terms of multiplying by an inverse when \(a\) has an inverse modulo \(n\), i.e., \(\gcd(a,n)=1\). Then:

\[
\frac{b}{a}\pmod n
\quad\text{is understood as}\quad
b\,a^{-1}\pmod n.
\]

If the gcd is not 1, one cannot arbitrarily "divide both sides by \(a\)". One must use the existence condition of linear congruences.

### RSA cryptography

During RSA key generation, a public exponent \(e\) is chosen such that:

\[
\gcd(e,\varphi(N))=1.
\]

Then a number \(d\) is found satisfying:

\[
ed\equiv1\pmod{\varphi(N)}.
\]

In other words, \(d\) is the modular inverse of \(e\) modulo \(\varphi(N)\). The coprimality condition guarantees the inverse exists; extended Euclid can compute the required coefficient.

### Period synchronization and circular indices

If a counter wraps around after \(n\) steps, its state can be represented by remainders modulo \(n\). To solve a condition like \(ax\equiv b\pmod n\), we need to know whether the coefficient \(a\) has an inverse. If not, the equation may have multiple solutions or no solution, depending on whether the gcd divides \(b\).

## 13. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Thinking every non-zero number has a modular inverse | The inverse exists if and only if \(\gcd(a,n)=1\). |
| Taking \(1/a\) in real numbers as a modular inverse | One must find an integer \(x\) satisfying \(ax\equiv1\pmod n\). |
| Dividing both sides of a congruence by any number | A coefficient can be canceled only when it is coprime to the modulus; otherwise, examine the gcd. |
| Thinking \(ax\equiv b\pmod n\) has only one solution or no solution | If \(d=\gcd(a,n)\) divides \(b\), there are exactly \(d\) solution classes modulo \(n\). |
| Using extended Euclid without checking gcd | Bézout coefficients give an inverse only when gcd equals 1. |
| Not normalizing solutions | Multiples of \(n\) can be added or subtracted; typically choose the representative in \(0,\ldots,n-1\). |
| Confusing the inverse existence condition with the linear solvability condition | An inverse requires gcd equal to 1; a linear congruence only requires gcd to divide \(b\). |

## 14. Self-check

**Question 1.** What is the inverse of 4 modulo 9?

**Hint:** Find \(x\) such that \(4x\equiv1\pmod9\). Since \(4\cdot7=28\equiv1\pmod9\), the inverse is 7.

**Question 2.** Does 10 have an inverse modulo 35?

**Hint:** No, because \(\gcd(10,35)=5\ne1\).

**Question 3.** Why does \(\gcd(a,n)=1\) guarantee a modular inverse exists?

**Hint:** By Bézout's identity, there exist \(u,v\) such that \(au+nv=1\). Taking modulo \(n\) gives \(au\equiv1\pmod n\).

**Question 4.** Solve \(5x\equiv3\pmod8\).

**Hint:** \(5^{-1}\equiv5\pmod8\), so \(x\equiv15\equiv7\pmod8\).

**Question 5.** How many distinct solutions modulo 20 does \(12x\equiv8\pmod{20}\) have?

**Hint:** \(\gcd(12,20)=4\) and \(4\mid8\), so there are exactly 4 solutions modulo 20.

**Question 6.** Does \(12x\equiv7\pmod{20}\) have a solution?

**Hint:** No, because \(\gcd(12,20)=4\) does not divide 7.

**Question 7.** In RSA, why is it necessary to choose \(e\) coprime to \(\varphi(N)\)?

**Hint:** So that an inverse \(d\) exists satisfying \(ed\equiv1\pmod{\varphi(N)}\).

## 15. Connection to upcoming topics

Modular inverses connect modular arithmetic to algebra on residue classes. The condition \(\gcd(a,n)=1\) identifies the elements that are multiplicatively invertible; extended Euclid provides an algorithm to compute the inverse; Euler's and Fermat's theorems give representations via exponentiation. When a coefficient is not invertible, the condition \(\gcd(a,n)\mid b\) still determines whether a linear congruence has solutions and how many solutions exist.

In computer science, these results support modular computation, cycle handling, solving equations over finite domains, and building components of public-key cryptography. When encountering a modular division or congruence equation, check the gcd first; then choose extended Euclid or the appropriate linear solving method to avoid invalid transformations.