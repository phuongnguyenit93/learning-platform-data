# Greatest common divisor and least common multiple

When simplifying a fraction, dividing objects into equal-sized groups, or finding when multiple cycles repeat together, we often need two fundamental concepts of arithmetic: the **greatest common divisor** and the **least common multiple**. The greatest common divisor helps find the largest common dividing unit; the least common multiple helps find the smallest positive number that is a multiple of all the numbers under consideration.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, number theory provides tools for reasoning about divisibility, congruences, algorithm correctness, and integer structure. This lesson belongs to the chapter **Number Theory and Modular Arithmetic**, focusing on the definitions of GCD and LCM, the relationship between them, the Euclidean algorithm, computation using prime factorization, and applications in computer science.

After this lesson, you can:

- Identify common divisors, common multiples, GCD, and LCM of integers.
- Compute GCD efficiently using the Euclidean algorithm and explain why the algorithm is correct.
- Compute LCM from GCD or from prime factorization.
- Use coprimality properties and Bézout's identity in divisibility problems.
- Distinguish when to use GCD and when to use LCM in a practical problem.
- Write pseudocode to compute GCD, LCM, and analyze basic complexity.

## 1. Common divisors and greatest common divisor

For positive integers a and b, a positive integer d is called a **common divisor** of a and b if d divides both a and b:

\[
d\mid a\quad\text{and}\quad d\mid b.
\]

The set of common divisors of a and b is the set of numbers that divide both numbers. The **greatest common divisor** (abbreviated GCD; often written UCLN in Vietnamese) is the largest positive common divisor:

\[
\boxed{\gcd(a,b)=\max\{d\in\mathbb{Z}_{>0}\mid d\mid a\text{ and }d\mid b\}.}
\]

For example, the positive divisors of 18 are `1, 2, 3, 6, 9, 18`; the positive divisors of 30 are `1, 2, 3, 5, 6, 10, 15, 30`. The common divisors are `1, 2, 3, 6`, so:

\[
\gcd(18,30)=6.
\]

The GCD is the greatest common divisor, not the sum or product of the common divisors.

### GCD of negative integers and 0

For integers a, b not both equal to 0, we adopt the convention:

\[
\gcd(a,b)=\gcd(|a|,|b|)\ge0.
\]

Therefore, the signs of the numbers do not affect the GCD. For instance:

\[
\gcd(-18,30)=\gcd(18,30)=6.
\]

For `a≠0`:

\[
\gcd(a,0)=|a|.
\]

Since every divisor of 0 divides 0, the common divisors of a and 0 are precisely the divisors of a. In some algebra texts, the additional convention `gcd(0,0)=0` is used; this lesson does not need the case where both inputs are 0.

## 2. Common multiples and least common multiple

For positive integers a and b, a positive integer m is called a **common multiple** if both a and b divide m:

\[
a\mid m\quad\text{and}\quad b\mid m.
\]

The **least common multiple** (abbreviated LCM; often written BCNN in Vietnamese) is the smallest positive common multiple:

\[
\boxed{\operatorname{lcm}(a,b)=\min\{m\in\mathbb{Z}_{>0}\mid a\mid m\text{ and }b\mid m\}.}
\]

For example, the positive multiples of 4 are `4, 8, 12, 16, 20, 24,...`; the positive multiples of 6 are `6, 12, 18, 24,...`. The smallest positive common multiple is 12, so:

\[
\operatorname{lcm}(4,6)=12.
\]

For non-zero integers, we take absolute values when computing LCM. If one input is 0, the common convention is `lcm(a,0)=0`, because 0 is the only non-negative common multiple of a and 0. In basic examples, we mainly consider two positive integers so that the LCM is a positive number.

## 3. Distinguishing GCD and LCM

GCD and LCM are both related to the divisibility relation but answer two different questions.

| Concept | Question to answer | Value chosen |
|---|---|---|
| GCD | What is the largest number that divides both a and b? | Largest positive common divisor |
| LCM | What is the smallest positive number divisible by both a and b? | Smallest positive common multiple |

Example with `a=12`, `b=18`:

- The positive common divisors are `1, 2, 3, 6`, so the GCD is 6.
- The positive common multiples start with `36, 72, 108,...`, so the LCM is 36.

Do not confuse "greatest common divisor" with "greatest common multiple". For two positive integers, the set of common multiples has infinitely many elements, so there is no greatest common multiple; what we need to find is the least common multiple.

## 4. The Euclidean algorithm for computing GCD

Listing all divisors of two numbers can be time-consuming when the input numbers are large. The **Euclidean algorithm** computes the GCD using division with remainder and is usually much more efficient.

For `a≥b>0`, by the division algorithm, there exist q and r such that:

\[
a=bq+r,\qquad 0\le r<b.
\]

Then:

\[
\boxed{\gcd(a,b)=\gcd(b,r).}
\]

We repeat the division until the remainder equals 0. The last non-zero divisor is the GCD.

### Why does division with remainder preserve the GCD?

Suppose `a=bq+r`.

- If d divides both a and b, then d also divides `a−bq=r`.
- If d divides both b and r, then d also divides `bq+r=a`.

Therefore, the set of common divisors of `(a,b)` is the same as the set of common divisors of `(b,r)`. The two pairs have the same GCD. This is the basis for the correctness of the Euclidean algorithm.

### Example: computing `gcd(252,105)`

Perform successive divisions:

\[
252=2\cdot105+42,
\]

\[
105=2\cdot42+21,
\]

\[
42=2\cdot21+0.
\]

The last non-zero remainder is 21. Therefore:

\[
\gcd(252,105)=21.
\]

We can concisely present the chain of equivalent GCDs:

\[
\gcd(252,105)=\gcd(105,42)
=\gcd(42,21)=21.
\]

### Pseudocode for the Euclidean algorithm

```text
gcd(a, b):
    a = abs(a)
    b = abs(b)

    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
```

In each loop iteration, the pair `(a,b)` is replaced by `(b, a mod b)`. The second number is always smaller than the first and non-negative, so the sequence of remainders decreases strictly while positive. Eventually b equals 0 and the algorithm terminates.

For inputs not both equal to 0, the returned result is the non-negative GCD. If both inputs are allowed to be 0, the code returns 0 according to the convention stated earlier.

## 5. Extended Euclidean algorithm and Bézout's identity

A deeper property of the GCD is **Bézout's identity**: for two integers a, b not both equal to 0, there exist integers x, y such that:

\[
\boxed{ax+by=\gcd(a,b).}
\]

The coefficients x and y are called Bézout coefficients. The extended Euclidean algorithm finds both the GCD and these two coefficients.

### Example with 252 and 105

From the division chain:

\[
252=2\cdot105+42,
\qquad 105=2\cdot42+21,
\]

we have:

\[
21=105-2\cdot42.
\]

Substitute `42=252−2·105`:

\[
\begin{aligned}
21&=105-2(252-2\cdot105)\\
&=5\cdot105-2\cdot252.
\end{aligned}
\]

Thus:

\[
252(-2)+105(5)=21.
\]

This is a Bézout representation of the GCD.

### Why is Bézout's identity useful?

If `gcd(a,b)=1`, there exist x, y such that:

\[
ax+by=1.
\]

This identity shows that two coprime numbers can be linearly combined to produce 1. In modular arithmetic, it is the foundation for finding modular inverses: if `gcd(a,m)=1`, from `ax+my=1` it follows that `ax≡1 (mod m)`, so x is the inverse of a modulo m.

For example, `gcd(7,26)=1` and:

\[
7\cdot15-26\cdot4=1.
\]

Hence `7·15≡1 (mod 26)`, meaning 15 is the inverse of 7 modulo 26.

## 6. Coprime integers

Two positive integers a and b are called **coprime** if:

\[
\gcd(a,b)=1.
\]

This does not mean that both a and b are prime numbers. For example, 8 and 15 are not prime numbers, yet they are coprime because they have no positive common divisor greater than 1.

Some useful properties:

- If a and b are coprime, no prime number divides both.
- If `gcd(a,b)=1` and `a|bc`, then `a|c` (Euclid's lemma).
- If `gcd(a,b)=1`, then `gcd(a,b^k)=1` for every positive integer k.
- If `gcd(a,b)=1` and `gcd(a,c)=1`, then `gcd(a,bc)=1`.

These properties are often used to simplify fractions, prove divisibility, and solve congruence equations.

### Euclid's lemma

If `gcd(a,b)=1` and `a|bc`, then `a|c`.

One proof uses Bézout's identity: since a and b are coprime, there exist x,y such that `ax+by=1`. Multiply both sides by c:

\[
acx+bcy=c.
\]

Both terms on the left are divisible by a: `a|acx` trivially and `a|bcy` because `a|bc`. Therefore `a|c`.

## 7. Computing LCM using GCD

For two positive integers a and b, we have the important identity:

\[
\boxed{\gcd(a,b)\cdot\operatorname{lcm}(a,b)=a\cdot b.}
\]

Therefore:

\[
\boxed{\operatorname{lcm}(a,b)=\frac{a\cdot b}{\gcd(a,b)}.}
\]

To avoid integer overflow in programs, one usually computes `a / gcd(a,b) * b` instead of `a*b / gcd(a,b)`, because dividing first can keep the intermediate product smaller. Even so, the final product may still exceed the numeric type's range; practical implementations need to choose a sufficiently wide numeric type or check for overflow.

### Why is the formula true?

The formula can be seen through prime factorization. Suppose:

\[
a=\prod_p p^{\alpha_p},\qquad
b=\prod_p p^{\beta_p},
\]

where only finitely many exponents are non-zero.

The GCD takes the smaller exponent at each prime factor:

\[
\gcd(a,b)=\prod_p p^{\min(\alpha_p,\beta_p)}.
\]

The LCM takes the larger exponent:

\[
\operatorname{lcm}(a,b)=\prod_p p^{\max(\alpha_p,\beta_p)}.
\]

Since for any two exponents:

\[
\min(\alpha,\beta)+\max(\alpha,\beta)=\alpha+\beta,
\]

multiplying the two expressions above gives:

\[
\gcd(a,b)\cdot\operatorname{lcm}(a,b)
=\prod_p p^{\alpha_p+\beta_p}=ab.
\]

### Example: computing `lcm(84,120)`

We have:

\[
84=2^2\cdot3\cdot7,
\qquad
120=2^3\cdot3\cdot5.
\]

The GCD takes the smallest exponents:

\[
\gcd(84,120)=2^2\cdot3=12.
\]

The LCM takes the largest exponents:

\[
\operatorname{lcm}(84,120)=2^3\cdot3\cdot5\cdot7=840.
\]

Check using the product formula:

\[
12\cdot840=10080=84\cdot120.
\]

## 8. Computing GCD and LCM using prime factorization

If the prime factorizations of the numbers are already known, GCD and LCM can be computed by the rules:

- GCD: take the prime factors appearing in both numbers, with the smallest exponents.
- LCM: take all prime factors appearing in at least one number, with the largest exponents.

Example:

\[
a=2^4\cdot3^2\cdot5,
\qquad b=2^2\cdot3\cdot7^2.
\]

It follows that:

\[
\gcd(a,b)=2^2\cdot3=12,
\]

\[
\operatorname{lcm}(a,b)=2^4\cdot3^2\cdot5\cdot7^2.
\]

The factorization method is useful when the factors are already known or the numbers are not too large. For large integers, factorization can be hard; the Euclidean algorithm is usually a more efficient way to compute GCD, and then the product formula is used to compute LCM.

## 9. Computing GCD and LCM of multiple numbers

We can extend pairwise:

\[
\gcd(a,b,c)=\gcd(\gcd(a,b),c),
\]

\[
\operatorname{lcm}(a,b,c)=\operatorname{lcm}(\operatorname{lcm}(a,b),c).
\]

Therefore, to compute the GCD or LCM of a list of numbers, we can fold them one by one from left to right. The folding operation is associative, so parenthesization can be changed without altering the result.

For example, with 24, 36, and 54:

\[
\gcd(24,36)=12,\qquad \gcd(12,54)=6,
\]

so `gcd(24,36,54)=6`.

For LCM:

\[
\operatorname{lcm}(24,36)=72,
\]

\[
\operatorname{lcm}(72,54)=216,
\]

so `lcm(24,36,54)=216`.

Do not directly apply the formula `gcd(a,b)·lcm(a,b)=ab` to three numbers by multiplying them all once in the same way. The basic formula stated here is for two numbers; for multiple numbers, fold pairwise or take the minimum/maximum prime exponents across all numbers.

## 10. Applications in computer science and daily life

### Simplifying fractions

To simplify a fraction `a/b` with b non-zero, divide both numerator and denominator by the GCD of `|a|` and `|b|`:

\[
\frac{a}{b}=\frac{a/d}{b/d},\qquad d=\gcd(|a|,|b|).
\]

Example:

\[
\frac{84}{120}=\frac{84/12}{120/12}=\frac7{10}.
\]

The result has a coprime numerator and denominator, so the fraction is in lowest terms.

### Dividing material into largest equal segments

There are two rods of lengths 84 cm and 120 cm. To cut both rods into equal segments, as long as possible and with no leftover material, the length of each segment must be a common divisor of 84 and 120. The maximum length is:

\[
\gcd(84,120)=12\text{ cm}.
\]

The first rod yields 7 segments, and the second rod yields 10 segments.

### Finding when cycles repeat together

One task runs every 12 minutes, and another task runs every 18 minutes. If both have just run at the same time, the next time they run together again after the smallest number of minutes is the least positive common multiple:

\[
\operatorname{lcm}(12,18)=36\text{ minutes}.
\]

GCD is usually suitable for problems dividing into the largest equal groups or units; LCM is usually suitable for problems synchronizing cycles.

### Common denominator in fraction addition

To add `1/6` and `1/8`, one can choose the least common denominator:

\[
\operatorname{lcm}(6,8)=24.
\]

Then:

\[
\frac16+\frac18=\frac4{24}+\frac3{24}=\frac7{24}.
\]

Choosing the LCM keeps the common denominator smallest, usually avoiding intermediate fractions with overly large numerators and denominators.

### Congruences and linear modular equations

The GCD also determines whether a linear congruence equation has a solution. For integers a, b and a positive integer m:

\[
ax\equiv b\pmod m
\]

has a solution if and only if:

\[
\gcd(a,m)\mid b.
\]

For example, the equation:

\[
6x\equiv8\pmod{14}
\]

has `gcd(6,14)=2`, and 2 divides 8, so the equation has solutions. Dividing both the coefficient and the right-hand side by 2, we get:

\[
3x\equiv4\pmod7.
\]

Since 3 has inverse 5 modulo 7 (`3·5=15≡1 mod 7`), multiply both sides by 5:

\[
x\equiv20\equiv6\pmod7.
\]

The solutions modulo 14 are `x≡6` and `x≡13 (mod 14)`. This example shows that GCD is the existence-checking step before finding solutions.

## 11. Complexity of the Euclidean algorithm

The Euclidean algorithm uses a series of divisions with remainder. At each step, the new remainder is smaller than the previous divisor. Therefore the values decrease and the algorithm definitely terminates.

The number of iterations of the Euclidean algorithm grows logarithmically with the smaller input. A classic result states that the case requiring the most steps occurs with consecutive pairs of numbers in the Fibonacci sequence. Therefore the number of divisions is `O(log min(a,b))` for positive a,b.

This explains why the Euclidean algorithm can compute the GCD of very large integers without listing divisors or performing a full prime factorization.

Pseudocode to compute both GCD and LCM:

```text
gcd(a, b):
    a = abs(a)
    b = abs(b)
    while b != 0:
        a, b = b, a mod b
    return a

lcm(a, b):
    if a == 0 or b == 0:
        return 0
    return abs((a / gcd(a, b)) * b)
```

In actual code, the division `a / gcd(a,b)` in the lcm function is an exact integer division because the GCD always divides a. When using bounded numeric types, it is still necessary to check for overflow when multiplying the result by b.

## 12. Common mistakes

- **Confusing GCD with LCM:** GCD is the greatest common divisor; LCM is the least positive common multiple.
- **Considering only positive numbers and forgetting signs:** for negative integers, GCD and LCM are usually computed on absolute values.
- **Stopping the Euclidean algorithm too early:** one must continue until the remainder is 0; the non-zero divisor at the final step is the GCD.
- **Swapping division arguments incorrectly:** from `gcd(a,b)` transition to `gcd(b,a mod b)`, not `gcd(a mod b,a mod b)`.
- **Computing LCM via direct product:** `a*b` may overflow before dividing by the GCD; one factor should be divided by the GCD first.
- **Confusing coprime with both being prime:** `8` and `15` are coprime even though both are composite.
- **Using the product formula for multiple numbers like the two-number formula:** one must fold sequentially or examine prime exponents across all numbers.
- **Ignoring the zero input case:** establish a consistent convention and handle it before dividing by the GCD in the LCM formula.
- **Using GCD when the problem asks when cycles coincide:** cycle synchronization problems usually need LCM.
- **Using LCM when the problem asks for the largest group size:** problems dividing evenly into the largest equal parts usually need GCD.

## 13. Procedure for solving GCD and LCM problems

When encountering a problem, follow this order:

1. **Identify the input numbers:** are they positive integers, arbitrary integers, or possibly 0?
2. **Interpret the requirement:** do we need to find a greatest common divisor or a least positive common multiple?
3. **Choose the method:** use the Euclidean algorithm to compute GCD; use the product formula to deduce LCM; use prime factorization if factorizations are already available.
4. **Compute:** record each division with remainder or the chosen prime exponents.
5. **Check the result:** GCD must divide both inputs; LCM must be a multiple of both.
6. **Check against context:** verify units, signs, and special cases such as 0.

## 14. Self-check exercises

**Exercise 1 – Finding GCD.** Compute `gcd(48,180)` by listing common divisors, then verify using the Euclidean algorithm.

**Exercise 2 – Euclidean algorithm.** Find `gcd(414,662)` using divisions with remainder. Write out the full sequence of remainders and explain why the last non-zero remainder is the GCD.

**Exercise 3 – Finding LCM.** Compute `lcm(84,120)` using the formula relating it to GCD. Check whether the result is divisible by both 84 and 120.

**Exercise 4 – Prime factorization.** Given `a=2^3·3^2·5` and `b=2^2·3·7`. Find GCD and LCM by choosing minimum/maximum exponents.

**Exercise 5 – Coprimality.** Determine whether the pairs `(14,25)`, `(21,35)`, and `(16,27)` are coprime. Explain why a pair of two composite numbers can still be coprime.

**Exercise 6 – Bézout.** Use the extended Euclidean algorithm to find integers x,y such that `30x+18y=gcd(30,18)`.

**Exercise 7 – Periods.** Two sensors send data every 20 seconds and 30 seconds respectively. If they just sent simultaneously, after how long will they send simultaneously again? Use LCM and explain.

**Exercise 8 – Congruences.** Determine whether the equation `8x≡6 (mod 14)` has a solution. Rely on the condition that GCD divides the right-hand side before solving.

**Synthesis exercise:** A workshop has two coils of wire of lengths 168 m and 210 m. The workshop wants to cut both coils into equal segments, as long as possible, with no leftover wire. Find the length of each segment, the number of segments from each coil, and the total number of segments. Next, if two testing machines run on cycles of 14 minutes and 21 minutes, calculate the shortest time until they simultaneously complete a cycle again. Explain why the two questions use two different concepts.

GCD helps find the largest common unit for even division; LCM helps find the smallest common multiple for synchronizing cycles. The Euclidean algorithm turns finding the GCD into a concise chain of divisions with remainder, while the formula `gcd(a,b)·lcm(a,b)=a·b` allows efficient computation of the LCM. Identify the exact question of the problem before choosing the tool.
