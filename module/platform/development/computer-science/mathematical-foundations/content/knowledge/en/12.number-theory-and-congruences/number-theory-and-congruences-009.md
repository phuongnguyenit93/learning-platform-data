# Modular addition, subtraction, multiplication, and exponentiation

In many problems, we do not need to know the exact value of a large integer, but only its remainder when divided by a fixed number m. A clock wraps back to the first hour after one cycle; an index in a circular array wraps back to the beginning after the last element; and many algorithms need to compute powers of large numbers while keeping only the remainder. These situations are described by **modular arithmetic**.

Modular arithmetic allows performing addition, subtraction, multiplication, and exponentiation such that the result is always reduced to a residue class. These operations are consistent because the congruence relation is compatible with addition, subtraction, and multiplication. Thanks to that, we can reduce numbers before or after computing and still obtain the same result modulo m.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, modular arithmetic helps model discrete structures and supports reasoning about algorithm correctness. It is also the foundation for hashing, computer arithmetic, circular counters, number-theoretic algorithms, and certain components of cryptography.

## Learning objectives

After this lesson, learners can:

- Define the congruence relation modulo m and the residue class of an integer.
- Explain why residue classes can be added, subtracted, and multiplied consistently.
- Perform modular addition, subtraction, multiplication, and exponentiation by reducing remainders.
- Apply the associative, commutative, and distributive laws in modular arithmetic.
- Compute modular exponentiation using exponentiation by squaring.
- Distinguish ordinary division from multiplication by a modular inverse.
- Determine when a number has a modular inverse modulo m using the greatest common divisor condition.
- Write algorithms and verify results of modular operations in computer science.

## 1. Congruence modulo and residue classes

Let m be a positive integer. Two integers a and b are called **congruent modulo m** if their difference is divisible by m:

\[
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
m\mid(a-b)
\]

This is equivalent to a and b having the same remainder when divided by m.

Example:

\[
17\equiv5\pmod{12}
\]

because \(17-5=12\) is divisible by 12. Similarly:

\[
-1\equiv6\pmod7
\]

because \(-1-6=-7\) is divisible by 7.

### 1.1. Canonical remainder

With m a positive integer, the Euclidean division theorem states that every integer a can be written uniquely as:

\[
a=qm+r,\qquad 0\leq r<m
\]

where q and r are integers. The value r is called the **canonical remainder** of a modulo m.

Examples:

- The canonical remainder of 17 modulo 12 is 5.
- The canonical remainder of 26 modulo 7 is 5.
- The canonical remainder of -1 modulo 7 is 6, because \(-1=(-1)\cdot7+6\).

In programming, the remainder operator in some languages can return a negative remainder when an operand is negative. When a canonical remainder in the range from 0 to m−1 is needed, the result must be normalized according to the language's convention.

### 1.2. Residue classes

The residue class of a modulo m is the set of all integers congruent to a:

\[
[a]_m=\{a+km\mid k\in\mathbb Z\}
\]

Example:

\[
[2]_5=\{\ldots,-8,-3,2,7,12,17,\ldots\}
\]

Two numbers have the same residue class if and only if they are congruent modulo m:

\[
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
[a]_m=[b]_m
\]

Modulo m, there are only m distinct residue classes, which can be represented by:

\[
[0]_m,[1]_m,\ldots,[m-1]_m
\]

This set of residue classes is denoted \(\mathbb Z/m\mathbb Z\), commonly read as "Z modulo m".

### 1.3. Why can numbers be replaced by remainders?

If \(a\equiv r\pmod m\), then a and r represent the same residue class. When only the result modulo m is of interest, we can replace a with r in operations compatible with congruence.

For example, replace 38 with 3 when computing modulo 5 because:

\[
38\equiv3\pmod5
\]

Therefore:

\[
38+9\equiv3+4\equiv2\pmod5
\]

Replacing large numbers with small remainders avoids computing with unnecessarily large values.

## 2. Modular addition

For integers a, b and positive m, modular addition is defined by:

\[
(a+b)\bmod m
\]

We can reduce each number before adding:

\[
a+b\equiv
(a\bmod m)+(b\bmod m)\pmod m
\]

In terms of residue classes:

\[
[a]_m+[b]_m=[a+b]_m
\]

### 2.1. Example

Compute \(38+29\pmod7\). We have:

\[
38\equiv3\pmod7,\qquad29\equiv1\pmod7
\]

Therefore:

\[
38+29\equiv3+1=4\pmod7
\]

The canonical remainder is 4. We can also add first: \(38+29=67\equiv4\pmod7\).

### 2.2. Properties of addition

Modular addition has the properties:

**Commutativity:**

\[
a+b\equiv b+a\pmod m
\]

**Associativity:**

\[
(a+b)+c\equiv a+(b+c)\pmod m
\]

**Additive identity (zero element):**

\[
a+0\equiv a\pmod m
\]

**Additive inverse (opposite element):**

\[
a+(-a)\equiv0\pmod m
\]

Therefore, the residue classes modulo m form an abelian group under addition.

### 2.3. Adding multiple numbers

When adding multiple numbers, we can reduce after each step:

\[
a_1+a_2+\cdots+a_n\pmod m
\]

Example:

\[
123+456+789\pmod{10}
\]

Only the units digits need to be considered:

\[
3+6+9=18\equiv8\pmod{10}
\]

The result is 8.

## 3. Modular subtraction

Modular subtraction is defined as:

\[
(a-b)\bmod m
\]

We have:

\[
a-b\equiv
(a\bmod m)-(b\bmod m)\pmod m
\]

Subtraction is equivalent to adding the additive inverse:

\[
a-b\equiv a+(-b)\pmod m
\]

### 3.1. Example with a negative result before normalization

Compute:

\[
3-8\pmod7
\]

We have \(3-8=-5\). Since:

\[
-5\equiv2\pmod7
\]

the canonical remainder is 2.

Another way is to reduce 8 first:

\[
8\equiv1\pmod7
\]

which gives:

\[
3-8\equiv3-1=2\pmod7
\]

### 3.2. Normalizing negative remainders

For an integer x and positive m, the canonical remainder is the element r in \(\{0,1,\ldots,m-1\}\) congruent to x.

In a programming language whose remainder operator returns a remainder with the same sign as the left operand, we can normalize by:

~~~text
normalize(x, m):
    r = x % m
    if r < 0:
        r = r + m
    return r
~~~

The pseudocode assumes m is positive. After normalization, the result always lies in the range from 0 to m−1.

### 3.3. Clock example

Suppose a clock displays hours from 0 to 11. If the current time is 3 o'clock and we go back 8 hours, we compute:

\[
3-8\equiv-5\equiv7\pmod{12}
\]

The result is 7 o'clock. The modulo model describes wrapping around past the start of the cycle.

## 4. Modular multiplication

Modular multiplication is defined as:

\[
(ab)\bmod m
\]

Compatibility allows reducing both factors before multiplying:

\[
ab\equiv
(a\bmod m)(b\bmod m)\pmod m
\]

In terms of residue classes:

\[
[a]_m\cdot[b]_m=[ab]_m
\]

### 4.1. Example

Compute:

\[
37\cdot24\pmod{11}
\]

We have:

\[
37\equiv4\pmod{11},\qquad24\equiv2\pmod{11}
\]

Therefore:

\[
37\cdot24\equiv4\cdot2=8\pmod{11}
\]

The canonical remainder is 8.

### 4.2. Properties of multiplication

Modular multiplication has the properties:

**Commutativity:**

\[
ab\equiv ba\pmod m
\]

**Associativity:**

\[
(ab)c\equiv a(bc)\pmod m
\]

**Multiplicative identity:**

\[
a\cdot1\equiv a\pmod m
\]

**Distributivity over addition:**

\[
a(b+c)\equiv ab+ac\pmod m
\]

Modular multiplication together with modular addition forms a commutative ring \(\mathbb Z/m\mathbb Z\). If m is prime, this structure is also a field; when m is composite, not every non-zero element has an inverse.

### 4.3. Product of multiple factors

For a product of multiple numbers, we can reduce after each multiplication:

\[
a_1a_2\cdots a_n\pmod m
\]

Example:

\[
12\cdot13\cdot14\pmod5
\]

Reduce:

\[
12\equiv2,\quad13\equiv3,\quad14\equiv4\pmod5
\]

So:

\[
12\cdot13\cdot14
\equiv2\cdot3\cdot4=24
\equiv4\pmod5
\]

Reducing step by step is especially useful when the original product is very large.

## 5. General rules and consistency of operations

Modular operations work well because congruence is compatible with addition, subtraction, and multiplication.

If:

\[
a\equiv a'\pmod m,\qquad
b\equiv b'\pmod m
\]

then:

\[
a+b\equiv a'+b'\pmod m
\]

\[
a-b\equiv a'-b'\pmod m
\]

and:

\[
ab\equiv a'b'\pmod m
\]

### 5.1. Proof of compatibility

From the congruence assumptions, there exist integers k and l such that:

\[
a-a'=km,\qquad b-b'=lm
\]

For addition:

\[
(a+b)-(a'+b')=(k+l)m
\]

Since the difference is divisible by m, the two sums are congruent modulo m.

For subtraction:

\[
(a-b)-(a'-b')=(k-l)m
\]

The two differences are also congruent modulo m.

For multiplication, write:

\[
ab-a'b'=a(b-b')+b'(a-a')
\]

Substitute the expressions from the assumptions:

\[
ab-a'b'=a(lm)+b'(km)=m(al+b'k)
\]

Since \(al+b'k\) is an integer, the difference is divisible by m. Therefore:

\[
ab\equiv a'b'\pmod m
\]

These proofs ensure the result does not depend on which representative we choose for a residue class.

### 5.2. Why does consistency matter?

The residue class [a] has infinitely many representatives: a, a+m, a−m, a+2m, etc. If adding or multiplying residue classes produced results that varied depending on the representative, operations on residue classes would not have a well-defined meaning.

Compatibility proves that even if each representative is replaced by a number congruent to it, the residue class of the result remains unchanged. Therefore, addition and multiplication are well-defined on \(\mathbb Z/m\mathbb Z\).

## 6. Modular exponentiation

For an integer a, non-negative integer n, and positive m, modular exponentiation is:

\[
a^n\bmod m
\]

We can reduce the base before raising to the power:

\[
a^n\equiv(a\bmod m)^n\pmod m
\]

### 6.1. Basic example

Compute:

\[
3^4\pmod7
\]

We have:

\[
3^2=9\equiv2\pmod7
\]

Therefore:

\[
3^4=(3^2)^2\equiv2^2=4\pmod7
\]

Thus the remainder is 4.

### 6.2. Exponent rules

For non-negative integers r, s:

\[
a^{r+s}\equiv a^r a^s\pmod m
\]

For non-negative r, s:

\[
(a^r)^s\equiv a^{rs}\pmod m
\]

For two bases a, b and non-negative exponent n:

\[
(ab)^n\equiv a^n b^n\pmod m
\]

These rules are consequences of the compatibility of multiplication and the definition of exponentiation via repeated multiplication.

### 6.3. Exponent equal to 0

By convention:

\[
a^0=1
\]

Therefore:

\[
a^0\equiv1\pmod m
\]

for positive m. When m = 1, the canonical remainder of 1 is 0; the congruence formula still holds.

## 7. Fast exponentiation by squaring

If n is large, multiplying a by itself n−1 times can be very slow. We can use the binary representation of the exponent and repeatedly square to reduce the number of multiplications.

Idea:

- If n is even, \(a^n=(a^{n/2})^2\).
- If n is odd, \(a^n=a\cdot a^{n-1}\).

At each step, reduce the result modulo m to keep intermediate numbers small.

### 7.1. Binary exponentiation algorithm

~~~text
modPow(a, n, m):
    result = 1 mod m
    base = normalize(a, m)

    while n > 0:
        if n is odd:
            result = (result * base) mod m

        base = (base * base) mod m
        n = floor(n / 2)

    return result
~~~

The algorithm assumes n is a non-negative integer and m is a positive integer. In practical implementations, one must use a numeric type or safe multiplication so that intermediate products do not overflow before taking modulo.

### 7.2. Example computing \(3^{13}\bmod7\)

We can compute successive squares:

\[
3^1\equiv3\pmod7
\]

\[
3^2=9\equiv2\pmod7
\]

\[
3^4\equiv2^2=4\pmod7
\]

\[
3^8\equiv4^2=16\equiv2\pmod7
\]

Since:

\[
13=8+4+1
\]

we have:

\[
\begin{aligned}
3^{13}
&=3^8\cdot3^4\cdot3\\
&\equiv2\cdot4\cdot3\\
&=24\\
&\equiv3\pmod7
\end{aligned}
\]

Thus:

\[
3^{13}\bmod7=3
\]

### 7.3. Complexity

In each loop iteration, the exponent n is halved using integer division. Therefore the number of iterations is \(O(\log n)\). Each iteration performs a constant number of modular multiplications.

If integer multiplication does not have constant cost due to large bit lengths, the cost of multiplication in terms of representation length must also be accounted for. Even so, compared to linear repeated multiplication in n, binary exponentiation drastically reduces the number of multiplications.

## 8. Modular inverses and division conditions

Modular division cannot be performed arbitrarily like real-number division. To divide by b modulo m, we need an inverse element of b.

An integer \(b^{-1}\) is called a **modular inverse modulo m** of b if:

\[
bb^{-1}\equiv1\pmod m
\]

A modular inverse exists if and only if:

\[
\gcd(b,m)=1
\]

In other words, b must be coprime to m.

### 8.1. Example with an inverse

Find the inverse of 3 modulo 7. We see:

\[
3\cdot5=15\equiv1\pmod7
\]

Thus:

\[
3^{-1}\equiv5\pmod7
\]

If we need to solve:

\[
3x\equiv2\pmod7
\]

multiply both sides by 5:

\[
x\equiv10\equiv3\pmod7
\]

The residue class solution is [3] modulo 7.

### 8.2. Example without an inverse

Consider 2 modulo 6. There is no integer x satisfying:

\[
2x\equiv1\pmod6
\]

because \(\gcd(2,6)=2\ne1\). Therefore 2 has no inverse modulo 6.

One cannot arbitrarily "divide both sides by 2" in a congruence modulo 6. For example:

\[
2\cdot1\equiv2\cdot4\pmod6
\]

yet:

\[
1\not\equiv4\pmod6
\]

Canceling the factor 2 on both sides loses information because 2 is not invertible modulo 6.

### 8.3. Finding an inverse using the extended Euclidean algorithm

The extended Euclidean algorithm finds integers x, y such that:

\[
bx+my=\gcd(b,m)
\]

If \(\gcd(b,m)=1\), we have:

\[
bx+my=1
\]

Taking modulo m:

\[
bx\equiv1\pmod m
\]

Therefore x is the inverse of b modulo m. If x is negative, normalize x to the canonical remainder.

### 8.4. Division when m is prime

If m is prime, every non-zero residue class has an inverse modulo m. Therefore \(\mathbb Z/m\mathbb Z\) is a field.

If m is composite, some non-zero residue classes may not have an inverse. For example, 2 is non-zero modulo 6 yet has no inverse modulo 6.

## 9. Combined example of operations

Consider modulo 9. Compute:

\[
(17+25)\cdot(14-8)^2\pmod9
\]

Reduce the components:

\[
17\equiv8,\quad25\equiv7,\quad14\equiv5,\quad8\equiv8\pmod9
\]

Therefore:

\[
17+25\equiv8+7=15\equiv6\pmod9
\]

and:

\[
14-8\equiv5-8=-3\equiv6\pmod9
\]

Next:

\[
6^2=36\equiv0\pmod9
\]

Thus:

\[
(17+25)(14-8)^2
\equiv6\cdot0=0\pmod9
\]

The result is 0. This example illustrates reducing after each operation. We do not need to compute the full integer expression before taking the remainder.

## 10. Applications in computer science

### 10.1. Circular indexing in arrays

For an array with n elements and 0-based indexing, circular index increment can be written as:

\[
next(i)=(i+1)\bmod n
\]

If \(n>0\), the last index n−1 wraps back to 0. Similarly, stepping back one position:

\[
prev(i)=(i-1)\bmod n
\]

In implementations, the result must be normalized so the index is non-negative. This structure is used in circular queues, circular buffers, and round-robin schedulers.

### 10.2. Hashing and key distribution

A simple hash function can map an integer key k into one of m slots:

\[
h(k)=k\bmod m
\]

The result is used as the hash table index. Multiple keys can yield the same remainder, so a collision-handling mechanism is required. The choice of m and the design of the hash function affect key distribution; using modulo alone does not guarantee uniform distribution.

### 10.3. Computing checksums

A simple checker can sum values and keep the remainder:

\[
checksum=(x_1+x_2+\cdots+x_n)\bmod m
\]

When data is split into multiple parts, the compatibility of addition allows computing partial checksums and then summing the checksums modulo m. This is the principle behind some simple sum checks, though a small-modulus checksum cannot detect all errors.

### 10.4. Cryptography and big-number arithmetic

Many arithmetic algorithms in cryptography use modular multiplication and modular exponentiation with very large integers. For example, public-key systems can be based on modular exponentiation and hard number-theoretic problems.

Fast exponentiation helps compute \(a^n\bmod m\) efficiently without forming a gigantic number \(a^n\). In practical cryptographic implementations, beyond operation correctness, one must also care about high-precision arithmetic, overflow prevention, data-dependent execution timing, and other security requirements.

### 10.5. Counters and periodic schedules

A finite counter can cycle through m states:

\[
c_{t+1}=(c_t+1)\bmod m
\]

This model is used for clocks, sampling cycles, hardware counters, and protocols with wrap-around sequence numbers. When comparing two counters that have wrapped around, additional rules are needed if one wants to infer chronological order; the congruence relation only indicates they share the same residue class.

## 11. Common mistakes

**Forgetting to take the canonical remainder.** A result like -2 modulo 7 is congruent to 5, but if an index or canonical representative is needed, it must be normalized into the range 0 to 6.

**Using a negative remainder as the canonical remainder.** Remainder rules differ across languages. Know the semantics of the operator and normalize when needed.

**Multiplying large numbers first and then taking modulo.** Intermediate products can overflow bounded integer types. Reduce after each step and use a sufficiently wide numeric type or safe modular multiplication.

**Doing modular division like real division.** Multiplying by a modular inverse is only allowed when the inverse exists, equivalent to \(\gcd(b,m)=1\).

**Canceling a factor without checking the condition.** From \(ac\equiv bc\pmod m\) one cannot always deduce \(a\equiv b\pmod m\). One can cancel c when c is invertible modulo m.

**Confusing congruence with equality.** \(17\equiv5\pmod{12}\) does not mean 17 equals 5; it says the two numbers belong to the same residue class modulo 12.

**Using exponent rules with negative exponents without considering inverses.** Negative powers modulo m are only defined when the base has an inverse modulo m.

**Applying theorems for prime moduli to composite moduli.** Not every non-zero element modulo m has an inverse if m is composite.

**Forgetting the condition that m is positive.** The definitions of canonical remainder and modular operations in this lesson assume m is a positive integer.

## 12. Procedure for modular computation

When evaluating a modular expression, follow these steps:

1. **Identify the modulus m.** Check that m is a positive integer.
2. **Reduce the inputs.** Bring each number to its canonical remainder in \(\{0,\ldots,m-1\}\).
3. **Apply the operation.** Use the corresponding addition, subtraction, multiplication, or exponentiation rule.
4. **Reduce after each step.** Do not keep values larger than necessary.
5. **For large exponents, use exponentiation by squaring.** Halve the exponent and square the base modulo m.
6. **For division, check for an inverse.** Only multiply by the inverse if the greatest common divisor with m equals 1.
7. **Normalize the result.** If a canonical remainder is required, bring the result to the range from 0 to m−1.
8. **Verify by another method.** For small examples, compute directly and then take modulo to cross-check.

## 13. Self-check exercises

### Exercise 1: Addition

Compute:

\[
48+37\pmod9
\]

**Answer:** \(48\equiv3\), \(37\equiv1\pmod9\). Sum \(3+1=4\), so the result is 4.

### Exercise 2: Subtraction

Compute:

\[
5-12\pmod8
\]

**Answer:** \(5-12=-7\equiv1\pmod8\). The canonical remainder is 1.

### Exercise 3: Multiplication

Compute:

\[
26\cdot19\pmod7
\]

**Answer:** \(26\equiv5\), \(19\equiv5\pmod7\). Product \(25\equiv4\pmod7\). The result is 4.

### Exercise 4: Exponentiation

Compute:

\[
2^{10}\pmod7
\]

**Answer:** \(2^3=8\equiv1\pmod7\). Since \(2^{10}=2^9\cdot2=(2^3)^3\cdot2\), the result is congruent to 2 modulo 7.

### Exercise 5: Fast exponentiation

Compute:

\[
3^{13}\pmod7
\]

**Answer:** \(3^2\equiv2\), \(3^4\equiv4\), \(3^8\equiv2\pmod7\). Since \(13=8+4+1\), we have \(3^{13}\equiv2\cdot4\cdot3=24\equiv3\pmod7\).

### Exercise 6: Modular inverse

Does 5 have an inverse modulo 12? If so, find an inverse.

**Answer:** Yes, because \(\gcd(5,12)=1\). We have \(5\cdot5=25\equiv1\pmod{12}\), so the inverse of 5 modulo 12 is 5.

### Exercise 7: Detecting invalid division

From \(2x\equiv2y\pmod6\), can we deduce \(x\equiv y\pmod6\)?

**Answer:** No. Choose x = 1, y = 4, then \(2x=2\), \(2y=8\), and \(2\equiv8\pmod6\), yet \(1\not\equiv4\pmod6\). One cannot cancel 2 because \(\gcd(2,6)\ne1\).

### Exercise 8: Circular index

A buffer has 10 positions, and the current index is 8. What is the next index after 5 steps?

**Answer:** \((8+5)\bmod10=13\bmod10=3\). The next index is 3.

## Conclusion

Modular congruence groups integers with the same remainder into residue classes. Compatibility of congruence ensures that addition, subtraction, and multiplication do not depend on the chosen representatives, so these operations can be performed directly on residue classes. Modular exponentiation is computed by repeated multiplication or more efficiently by exponentiation by squaring. Division requires a modular inverse and is only valid when the divisor is coprime to the modulus. These rules help handle large numbers, circular indices, hashing, checksums, and arithmetic operations in algorithms in a controlled manner.
