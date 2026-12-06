# Divisibility, divisors, and multiples

In computer science, many problems require checking whether a number can be divided evenly into groups, determining evenly spaced positions, splitting data into equal-sized blocks, or finding a common period of multiple processes. These operations rely on fundamental concepts of arithmetic: **divisibility**, **divisors**, and **multiples**.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics.

## 1. Definition of divisibility

For two integers \(a,b\), we say that **\(a\) divides \(b\)** if there exists an integer \(k\) such that:

\[
b=a\cdot k.
\]

Denoted by \(a\mid b\). In this lesson, the divisor \(a\) must be non-zero.

\[
a\mid b\iff \exists k\in\mathbb{Z}:\ b=ak,\quad a\neq0.
\]

For example: \(3\mid12\), because \(12=3\cdot4\); \(5\mid-20\), because \(-20=5\cdot(-4)\); \(7\nmid30\), because there is no integer \(k\) such that \(30=7k\).

For every \(a\neq0\), we have \(a\mid0\) and \(a\mid a\). By convention, \(0\) is not used as a divisor because division by \(0\) is undefined.

## 2. Divisors and multiples

If \(a\mid b\), we call \(a\) a **divisor** of \(b\), and \(b\) a **multiple** of \(a\). The multiples of \(4\) in the integers are:

\[
\ldots,-12,-8,-4,0,4,8,12,16,\ldots
\]

The positive divisors of \(18\) are \(\{1,2,3,6,9,18\}\). For a positive integer \(n\), every positive divisor of \(n\) lies in the interval from \(1\) to \(n\), so the set of positive divisors is finite.

| Concept | Question | Example with \(6\) |
|---|---|---|
| Divisor | Which number multiplied by an integer gives \(6\)? | \(1,2,3,6\) |
| Multiple | \(6\) multiplied by which integer? | \(\ldots,-6,0,6,12,\ldots\) |

## 3. Basic properties

**Reflexivity:** for \(a\neq0\), \(a\mid a\), because \(a=a\cdot1\).

**Transitivity:** if \(a\mid b\) and \(b\mid c\), then \(a\mid c\). Indeed, write \(b=am\), \(c=bn\) with \(m,n\in\mathbb{Z}\). Then \(c=a(mn)\), so \(a\mid c\).

**Multiplication by an integer:** if \(a\mid b\), then \(a\mid bc\) for all \(c\in\mathbb{Z}\), because \(b=ak\) implies \(bc=a(kc)\).

**Linear combination:** if \(a\mid b\) and \(a\mid c\), then for all \(m,n\in\mathbb{Z}\):

\[
a\mid(mb+nc).
\]

Because \(b=ar,c=as\), we have \(mb+nc=a(mr+ns)\). The cases \(a\mid(b+c)\) and \(a\mid(b-c)\) follow as consequences.

**Sign change:** if \(a\mid b\), then \((-a)\mid b\), \(a\mid(-b)\), and \((-a)\mid(-b)\).

**Magnitude comparison:** if \(a\mid b\) and \(b\neq0\), then \(|a|\leq|b|\). Since \(b=ak\), \(k\neq0\), we have \(|k|\geq1\) and \(|b|=|a||k|\geq|a|\).

Divisibility is not symmetric: \(3\mid12\), but \(12\nmid3\). If \(a,b\) are positive and \(a\mid b,b\mid a\), then \(a=b\).

## 4. Euclidean division theorem

For any integer \(a\) and positive integer \(d\), there exist unique \(q,r\in\mathbb{Z}\) such that:

\[
a=dq+r,\qquad 0\leq r<d.
\]

\(q\) is the integer quotient, and \(r\) is the remainder. For example \(23=5\cdot4+3\). With a negative dividend, the Euclidean remainder is still non-negative: \(-17=5\cdot(-4)+3\).

From this theorem:

\[
d\mid a\iff r=0.
\]

For example \(6\mid42\) because \(42=6\cdot7+0\), but \(6\nmid43\) because \(43=6\cdot7+1\).

A function to check divisibility in Java:

~~~java
boolean divides(int divisor, int value) {
    if (divisor == 0) {
        throw new IllegalArgumentException("Divisor must be non-zero");
    }
    return value % divisor == 0;
}
~~~

In Java, the remainder can be negative when the dividend is negative, but checking whether the remainder equals \(0\) is still valid for determining divisibility. The program needs to handle the case of a zero divisor separately.

## 5. Common divisors and greatest common divisor

\(d\neq0\) is a common divisor of \(a,b\) if \(d\mid a\) and \(d\mid b\). The greatest positive common divisor is denoted \(\gcd(a,b)\).

For example, the positive common divisors of \(18\) and \(30\) are \(\{1,2,3,6\}\), hence \(\gcd(18,30)=6\).

For \(24\) and \(36\):

\[
Div^+(24)=\{1,2,3,4,6,8,12,24\},
\]
\[
Div^+(36)=\{1,2,3,4,6,9,12,18,36\}.
\]

The greatest positive common divisor is \(12\), so \(\gcd(24,36)=12\). Listing is suitable for small numbers; the Euclidean algorithm is more suitable when numbers are large.

## 6. Common multiples and least common multiple

\(m\) is a common multiple of \(a,b\) if \(a\mid m\) and \(b\mid m\). For two positive integers, the least positive common multiple is denoted \(\operatorname{lcm}(a,b)\).

The positive multiples of \(4\) are \(4,8,12,16,\ldots\); the positive multiples of \(6\) are \(6,12,18,24,\ldots\). Therefore \(\operatorname{lcm}(4,6)=12\).

For \(a,b>0\):

\[
\gcd(a,b)\cdot\operatorname{lcm}(a,b)=a\cdot b.
\]

For example \(\gcd(12,18)=6\), \(\operatorname{lcm}(12,18)=36\), and \(6\cdot36=12\cdot18\).

## 7. Prime factorization and counting divisors

For example:

\[
60=2^2\cdot3\cdot5.
\]

Each positive divisor of \(60\) has the form \(2^a3^b5^c\), with \(a\in\{0,1,2\}\), \(b,c\in\{0,1\}\). The number of ways to choose the tuple of exponents is \(3\cdot2\cdot2=12\), so \(60\) has \(12\) positive divisors.

In general, if \(n=p_1^{e_1}\cdots p_k^{e_k}>1\) is the prime factorization where \(p_i\) are pairwise distinct primes and \(e_i\) are positive integers, the number of positive divisors is:

\[
\tau(n)=\prod_{i=1}^{k}(e_i+1).
\]

## 8. Applications in computer science

- **Grouping data:** there are \(n\) records, with \(k\) records per group and no remainder when \(k\mid n\). For example, \(120\) records divided into groups of \(8\) elements form \(15\) groups.
- **Periodic scheduling:** if one task runs every \(a\) seconds and another task runs every \(b\) seconds, the smallest positive time when they run together again is \(\operatorname{lcm}(a,b)\). With periods of \(4\) and \(6\) seconds, the common time is after \(12\) seconds.
- **Data alignment:** a memory region of size \(n\) bytes is aligned to \(k\)-byte blocks when \(k\mid n\). Otherwise, padding can be added to reach the next multiple.
- **Period checking:** the condition \(k\mid i\) determines whether a counter \(i\) has reached a milestone every \(k\) steps.

## 9. Common mistakes

- Confusing \(a\mid b\): \(a\) is the divisor, \(b\) is the multiple.
- Using \(0\) as a divisor.
- Assuming the Euclidean remainder is always positive; the exact condition is \(0\leq r<d\) with \(d>0\).
- Confusing divisibility with approximate division; a remainder equal to \(0\) is required.
- Listing negative divisors as well when the problem only asks for positive divisors.
- Confusing common divisors with common multiples.
- Applying the GCD–LCM identity without checking the hypotheses; the formula in the lesson is used for \(a,b>0\).

## 10. Procedure for solving divisibility problems

1. Identify the number domain: integers, positive integers, or natural numbers.
2. Rewrite \(a\mid b\) as \(b=ak\), with \(k\in\mathbb{Z}\) and \(a\neq0\).
3. If needed, use \(b=aq+r\), \(0\leq r<a\) with \(a>0\).
4. Transform expressions using the addition, subtraction, and multiplication properties of multiples.
5. Determine whether the problem asks for the greatest common divisor or the least common multiple.
6. Verify the result using the definition or remainder.
7. When writing programs, handle zero divisors, boundary values, and data type limits.

## 11. Self-check exercises

**Exercise 1.** True or false: \(4\mid28\), \(6\mid35\), \(5\mid0\), \(0\mid5\).

**Exercise 2.** List the positive divisors of \(24\) and the first five non-negative multiples of \(5\).

**Exercise 3.** Prove that if \(d\mid a\) and \(d\mid b\), then \(d\mid(3a-2b)\).

**Exercise 4.** Find the quotient and remainder when dividing \(-23\) by \(6\) according to the Euclidean division theorem.

**Exercise 5.** Find \(\gcd(24,36)\) and \(\operatorname{lcm}(24,36)\).

**Exercise 6.** Can \(168\) records be divided into groups of \(12\) records with no remainder? How many groups are there?

**Exercise 7.** Two tasks run every \(8\) seconds and \(12\) seconds respectively. If they start at the same time, after how long will they run together again?

### Suggested answers

1. \(4\mid28\) is true; \(6\nmid35\); \(5\mid0\) is true; \(0\mid5\) is undefined because \(0\) is not a divisor by convention.
2. Positive divisors of \(24\): \(\{1,2,3,4,6,8,12,24\}\). First five non-negative multiples of \(5\): \(0,5,10,15,20\).
3. Write \(a=dr,b=ds\) with \(r,s\in\mathbb{Z}\). Then \(3a-2b=d(3r-2s)\), so \(d\mid(3a-2b)\).
4. \(-23=6\cdot(-4)+1\). Quotient \(q=-4\), remainder \(r=1\).
5. \(\gcd(24,36)=12\); \(\operatorname{lcm}(24,36)=24\cdot36/12=72\).
6. Yes, because \(168=12\cdot14\), so there are \(14\) groups.
7. \(\operatorname{lcm}(8,12)=24\), so after \(24\) seconds.

## Conclusion

Divisibility \(a\mid b\) expresses that \(b\) is an integer multiple of \(a\), or \(a\) is a divisor of \(b\). The divisibility relation is reflexive, transitive, and preserved under integer linear combinations of multiples with a common divisor. The Euclidean division theorem adds a unique quotient and remainder, in which divisibility is equivalent to a remainder of \(0\). The concepts of common divisor, greatest common divisor, common multiple, and least common multiple help solve grouping, data alignment, and period synchronization problems in computer science.
