# Primes, composites, and prime factorization

Prime numbers are the basic building blocks of arithmetic. Every integer greater than 1 is either a prime number or can be factored into a product of prime numbers. The fundamental theorem of arithmetic also states that this factorization is unique up to the order of the factors.

Recognizing prime numbers and factoring a number into prime factors helps solve divisibility problems, find the greatest common divisor, find the least common multiple, simplify fractions, and build many algorithms. In computer science, these concepts appear in cryptography, arithmetic checking, big integer processing, and problems involving cycles.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building a mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After this lesson, learners can:

- Distinguish prime numbers, composite numbers, and the number 1.
- Apply divisibility properties and Euclid's lemma.
- Explain the fundamental theorem of arithmetic regarding the existence and uniqueness of prime factorization.
- Factor a positive integer into a product of powers of prime numbers.
- Use prime factorization to compute the greatest common divisor and the least common multiple.
- Test primality using trial division and the sieve of Eratosthenes.
- Connect divisibility, prime numbers, and prime factorization with congruences and computer science applications.

## 1. Divisibility and divisors

The concepts of prime and composite numbers are built from the divisibility relation.

For two integers \(a,b\), where \(a\ne0\), we say \(a\) **divides** \(b\), denoted:

\[
a\mid b,
\]

if there exists an integer \(k\) such that:

\[
b=ak.
\]

When \(a\mid b\), \(a\) is called a divisor of \(b\), and \(b\) is a multiple of \(a\).

For example:

\[
3\mid 18
\]

because \(18=3\cdot6\), whereas:

\[
4\nmid 18
\]

because there does not exist an integer \(k\) such that \(18=4k\).

In lessons on prime numbers, we usually consider the positive divisors of a positive integer.

### 1.1. Some divisibility properties

For \(a,b,c\in\mathbb{Z}\):

- \(a\mid a\), because \(a=a\cdot1\).
- If \(a\mid b\) and \(b\mid c\), then \(a\mid c\).
- If \(a\mid b\) and \(a\mid c\), then \(a\mid(b+c)\) and \(a\mid(b-c)\).
- If \(a\mid b\), then \(a\mid bc\) for all \(c\in\mathbb{Z}\).
- If \(a\mid b\) and \(b\ne0\), then \(|a|\leq|b|\).

For example, because \(5\mid20\) and \(5\mid35\), we have:

\[
5\mid(20+35)=55
\]

and:

\[
5\mid(35-20)=15.
\]

These properties are used to prove lemmas about prime numbers and transform divisibility expressions.

### 1.2. Positive divisors and number of divisors

For \(n>0\), the set of positive divisors of \(n\) is:

\[
D(n)=\{d\in\mathbb{Z}_{>0}\mid d\mid n\}.
\]

For example:

\[
D(12)=\{1,2,3,4,6,12\}.
\]

Every positive integer has at least two positive divisors, \(1\) and itself, except for 1 which has only one positive divisor.

The number of positive divisors of \(n\), commonly denoted \(\tau(n)\), will be easily calculated once the prime factorization of \(n\) is known.

## 2. Prime numbers and composite numbers

### 2.1. Definition of a prime number

A positive integer \(p>1\) is a **prime number** if it has exactly two positive divisors:

\[
1\quad\text{and}\quad p.
\]

Examples:

\[
2,3,5,7,11,13,17,19
\]

are all prime numbers.

The number 2 is the only even prime number. Every even number greater than 2 is divisible by 2 and has a positive divisor other than 1 and itself, so it is composite.

### 2.2. Definition of a composite number

A positive integer \(n>1\) is a **composite number** if it has a positive divisor other than 1 and other than itself.

Examples:

- \(4=2\cdot2\).
- \(6=2\cdot3\).
- \(12=3\cdot4\).
- \(21=3\cdot7\).

These numbers all have more than two positive divisors, so they are composite.

### 2.3. The number 1 is neither prime nor composite

The number 1 has only one positive divisor, which is 1. Because the definition of a prime number requires exactly two positive divisors and the definition of a composite number requires having a positive divisor other than 1 and itself:

\[
\boxed{1\text{ is neither prime nor composite.}}
\]

This convention is very important so that the prime factorization theorem has uniqueness.

### 2.4. Classification table

| Number \(n\) | Positive divisors | Classification |
|---:|---|---|
| 1 | \(1\) | Neither prime nor composite |
| 2 | \(1,2\) | Prime |
| 3 | \(1,3\) | Prime |
| 4 | \(1,2,4\) | Composite |
| 5 | \(1,5\) | Prime |
| 9 | \(1,3,9\) | Composite |
| 11 | \(1,11\) | Prime |
| 15 | \(1,3,5,15\) | Composite |

Every positive integer greater than 1 belongs to exactly one of two types: prime or composite.

## 3. Important properties of prime numbers

Prime numbers have properties that help analyze and prove arithmetic results.

### 3.1. Every integer greater than 1 has at least one prime divisor

For every integer \(n>1\), there exists a prime number \(p\) such that:

\[
p\mid n.
\]

**Reason:** Among the positive divisors of \(n\) greater than 1, choose the smallest divisor \(d\). If \(d\) were composite, then \(d=uv\) with \(1<u<d\), \(1<v<d\). Since \(d\mid n\), we have \(u\mid n\), contradicting the minimality of \(d\). Therefore \(d\) must be prime.

This result guarantees that when starting to factor a number greater than 1, we can always find a first prime factor.

### 3.2. Euclid's lemma

**Euclid's lemma:** If \(p\) is prime and:

\[
p\mid ab,
\]

then:

\[
\boxed{p\mid a\quad\text{or}\quad p\mid b.}
\]

For example, \(7\mid 42=6\cdot7\), and 7 divides the second factor. If \(5\mid 30=6\cdot5\), similarly 5 divides the second factor.

The importance of the lemma does not lie in examples where one factor is obviously divisible by \(p\), but in the general conclusion: a prime dividing a product must divide at least one factor.

**Proof sketch:** Suppose \(p\nmid a\). Since \(p\) is prime, the greatest common divisor of \(p\) and \(a\) equals 1:

\[
\gcd(p,a)=1.
\]

By Bézout's identity, there exist \(x,y\in\mathbb{Z}\) such that:

\[
xp+ya=1.
\]

Multiply both sides by \(b\):

\[
xpb+yab=b.
\]

Since \(p\mid xpb\) and the hypothesis \(p\mid ab\) gives \(p\mid yab\), \(p\) divides the sum on the left-hand side. Therefore \(p\mid b\).

Thus if \(p\) does not divide \(a\), it must divide \(b\), proving the lemma.

The condition that \(p\) is prime is essential. If replaced by the composite number 6, the analogous conclusion no longer holds: \(6\mid2\cdot3\), yet \(6\nmid2\) and \(6\nmid3\).

### 3.3. There are infinitely many prime numbers

The set of prime numbers has no greatest element; there are infinitely many prime numbers.

**Proof by contradiction (Euclid's idea):**

Suppose there are only finitely many prime numbers:

\[
p_1,p_2,\ldots,p_k.
\]

Consider the number:

\[
N=p_1p_2\cdots p_k+1.
\]

By the property in the previous section, \(N>1\) has at least one prime divisor \(q\). However, when dividing \(N\) by any \(p_i\), we always get remainder 1. Thus no \(p_i\) divides \(N\), meaning \(q\) is not in the listed collection. This contradicts the assumption that the list contains all prime numbers.

Therefore, there are infinitely many prime numbers.

The number \(N\) in the proof is not necessarily prime; what is needed is that it has a prime divisor that does not appear in the assumed list.

## 4. Fundamental theorem of arithmetic

The fundamental theorem of arithmetic states:

**Every positive integer \(n>1\) can be represented as a product of prime numbers, and that representation is unique up to the order of the factors.**

In other words, there exist distinct prime numbers \(p_1,\ldots,p_k\) and positive integer exponents \(e_1,\ldots,e_k\) such that:

\[
\boxed{
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k}.
}
\]

This representation is called the **prime factorization**.

Example:

\[
360=2^3\cdot3^2\cdot5.
\]

There is no other way to factor it into a product of prime numbers with a different tuple of exponents, except by changing the order of the factors.

### 4.1. Why does a factorization always exist?

This can be proved by strong induction on \(n\).

- If \(n\) is prime, \(n\) itself is already a product of one prime number.
- If \(n\) is composite, write \(n=ab\) with \(1<a<n\), \(1<b<n\). By the induction hypothesis, both \(a\) and \(b\) can be factored into products of prime numbers. Multiplying those two representations gives a factorization of \(n\).

Therefore every \(n>1\) has a prime factorization.

### 4.2. Why is the factorization unique?

Suppose a number has two representations:

\[
n=p_1p_2\cdots p_r
=q_1q_2\cdots q_s,
\]

where all \(p_i,q_j\) are prime numbers, allowing repeated factors.

Since \(p_1\mid q_1q_2\cdots q_s\), by Euclid's lemma, \(p_1\) must divide one of the \(q_j\). Since \(q_j\) is prime, it follows that \(p_1=q_j\). We can reorder so that the two equal factors sit side by side and cancel them on both sides.

Repeating this process, the prime factors in the two representations must match with the same multiplicities. Therefore the factorization is unique up to order.

### 4.3. Standard exponential form

Instead of writing a factor repeated multiple times, we group identical factors into powers:

\[
\begin{aligned}
72&=2\cdot2\cdot2\cdot3\cdot3\\
&=2^3\cdot3^2.
\end{aligned}
\]

This standard form makes computation easier, especially when finding divisors, multiples, the greatest common divisor, and the least common multiple.

For \(n=1\), the prime factorization can be viewed as the empty product, equal to 1. This convention is useful in some general formulas, even though 1 has no prime factors.

## 5. Methods for factoring a number into prime factors

The basic way to factor a positive integer is trial division successively by small prime numbers.

### 5.1. Trial division procedure

For a number to factor \(n>1\):

1. Start from the smallest prime number, 2.
2. If the number under consideration is divisible by \(p\), divide repeatedly by \(p\) until it is no longer divisible.
3. Record the number of divisions; that is the exponent of \(p\).
4. Move to the next prime number.
5. Stop when \(p^2\) is greater than the remaining part.
6. If the remaining part is greater than 1, that part is a prime number and is added to the factorization.

It is only necessary to test up to the square root of the current number. If the remaining number is composite, it must have at least one prime divisor not exceeding its square root.

### 5.2. Example: factoring 7560

We divide successively:

| Division | Result | Multiplicity |
|---|---:|---:|
| \(7560\div2\) | 3780 | |
| \(3780\div2\) | 1890 | |
| \(1890\div2\) | 945 | \(2^3\) |
| \(945\div3\) | 315 | |
| \(315\div3\) | 105 | |
| \(105\div3\) | 35 | \(3^3\) |
| \(35\div5\) | 7 | \(5^1\) |
| \(7\div7\) | 1 | \(7^1\) |

Therefore:

\[
\boxed{7560=2^3\cdot3^3\cdot5\cdot7.}
\]

Check:

\[
2^3\cdot3^3\cdot5\cdot7
=8\cdot27\cdot5\cdot7
=7560.
\]

### 5.3. Example: factoring 1001

Try dividing by small prime numbers:

\[
1001\div7=143.
\]

Continue:

\[
143\div11=13.
\]

All 7, 11, and 13 are prime numbers, so:

\[
\boxed{1001=7\cdot11\cdot13.}
\]

### 5.4. Why is it only necessary to test up to the square root?

If \(n\) is composite, we can write:

\[
n=ab,\qquad1<a\leq b<n.
\]

If both \(a\) and \(b\) were greater than \(\sqrt n\), their product would be greater than \(n\), a contradiction. Therefore:

\[
a\leq\sqrt n.
\]

Since \(a\) has at least one prime divisor, \(n\) must have a prime divisor not exceeding \(\sqrt n\).

Therefore, if no prime number \(p\leq\sqrt n\) divides \(n\), then \(n\) is prime.

### 5.5. Pseudocode for factorization

~~~text
factorize(n):
    factors = []
    p = 2

    while p * p <= n:
        exponent = 0

        while n % p == 0:
            n = n div p
            exponent = exponent + 1

        if exponent > 0:
            append (p, exponent) to factors

        p = next integer

    if n > 1:
        append (n, 1) to factors

    return factors
~~~

This is simple pseudocode that tests every integer as a candidate. In practical implementations, one can iterate only over prime numbers to reduce the number of trials. Division in the pseudocode is understood as integer division because it is only executed when the remainder is 0.

## 6. Computing the number of divisors from prime factorization

If:

\[
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k},
\]

then each positive divisor of \(n\) has the form:

\[
d=p_1^{a_1}p_2^{a_2}\cdots p_k^{a_k}
\]

with:

\[
0\leq a_i\leq e_i.
\]

Each exponent \(a_i\) has \(e_i+1\) independent choices. Therefore the number of positive divisors of \(n\) is:

\[
\boxed{
\tau(n)=(e_1+1)(e_2+1)\cdots(e_k+1).
}
\]

Example:

\[
360=2^3\cdot3^2\cdot5^1.
\]

The number of positive divisors is:

\[
\tau(360)=(3+1)(2+1)(1+1)=24.
\]

There is no need to list all 24 divisors to know the count.

### 6.1. Example of listing divisors

With:

\[
12=2^2\cdot3,
\]

each divisor has the form \(2^a3^b\), where \(a\in\{0,1,2\}\), \(b\in\{0,1\}\).

The divisors are:

\[
1,2,3,4,6,12.
\]

There are:

\[
(2+1)(1+1)=6
\]

positive divisors.

## 7. Greatest common divisor and least common multiple

Prime factorization helps quickly compute two important quantities: the greatest common divisor (GCD) and the least common multiple (LCM).

### 7.1. Exponent rule

Suppose two positive integers have factorizations:

\[
a=\prod_i p_i^{\alpha_i},\qquad
b=\prod_i p_i^{\beta_i}.
\]

Then:

\[
\boxed{
\gcd(a,b)=\prod_i p_i^{\min(\alpha_i,\beta_i)}
}
\]

and:

\[
\boxed{
\operatorname{lcm}(a,b)=\prod_i p_i^{\max(\alpha_i,\beta_i)}.
}
\]

For a prime number that does not appear in a factorization, its corresponding exponent is treated as 0.

GCD takes the smaller exponent because a common divisor cannot contain more copies of a prime factor than the number with fewer of that factor. LCM takes the larger exponent to be a multiple of both numbers.

### 7.2. Example

Given:

\[
360=2^3\cdot3^2\cdot5
\]

and:

\[
840=2^3\cdot3\cdot5\cdot7.
\]

Greatest common divisor:

\[
\begin{aligned}
\gcd(360,840)
&=2^3\cdot3^1\cdot5^1\\
&=120.
\end{aligned}
\]

Least common multiple:

\[
\begin{aligned}
\operatorname{lcm}(360,840)
&=2^3\cdot3^2\cdot5\cdot7\\
&=2520.
\end{aligned}
\]

We can verify with the identity:

\[
\boxed{
\gcd(a,b)\cdot\operatorname{lcm}(a,b)=ab
}
\]

for positive integers \(a,b\). In the example:

\[
120\cdot2520=360\cdot840.
\]

### 7.3. Divisibility relation via exponents

Given:

\[
a=\prod_i p_i^{\alpha_i},\qquad
b=\prod_i p_i^{\beta_i}.
\]

Then:

\[
\boxed{
a\mid b
\iff
\alpha_i\leq\beta_i\text{ for all }i.
}
\]

Example:

\[
12=2^2\cdot3,\qquad
60=2^2\cdot3\cdot5.
\]

The exponents of 12 do not exceed the corresponding exponents in 60, so \(12\mid60\).

Conversely, \(18=2\cdot3^2\) does not divide 60 because the exponent of 3 in 18 is 2, which is greater than the exponent 1 of 3 in 60.

## 8. Divisibility and congruences

Prime numbers connect directly to congruences. For integers \(a,b\) and a positive integer \(m\), we write:

\[
a\equiv b\pmod m
\]

if \(m\mid(a-b)\).

This means \(a\) and \(b\) have the same remainder when divided by \(m\).

In particular:

\[
n\equiv0\pmod p
\iff p\mid n.
\]

Therefore, checking whether a number is divisible by \(p\) is checking its remainder modulo \(p\).

### 8.1. Divisibility rules for 3 and 9

In decimal, write:

\[
n=a_0+10a_1+10^2a_2+\cdots+10^ka_k.
\]

Since:

\[
10\equiv1\pmod9
\]

and:

\[
10\equiv1\pmod3,
\]

we have:

\[
n\equiv a_0+a_1+\cdots+a_k\pmod9
\]

and similarly modulo 3.

Therefore, a number is divisible by 3 (or 9) if and only if the sum of its digits is divisible by 3 (or 9).

For example, \(7560\) has digit sum:

\[
7+5+6+0=18.
\]

Since 18 is divisible by 9, 7560 is divisible by 9.

### 8.2. Divisibility rule for 11

We have:

\[
10\equiv-1\pmod{11}.
\]

Therefore, powers of 10 alternate between being congruent to 1 and \(-1\). A number is divisible by 11 if the difference between the sums of digits at alternating positions is divisible by 11.

For example, with 121:

\[
1-2+1=0.
\]

Hence \(121\equiv0\pmod{11}\), or \(11\mid121\).

Divisibility rules are applications of congruences that help detect whether a small prime number is a divisor of a large number.

## 9. Primality testing

A common problem is determining whether a positive integer \(n>1\) is prime.

### 9.1. Trial division

By the result in section 5, it suffices to check prime numbers \(p\leq\sqrt n\).

- If some \(p\) divides \(n\), then \(n\) is composite.
- If no prime number in that range divides \(n\), then \(n\) is prime.

For example, check 97:

\[
\sqrt{97}\approx9.85.
\]

Only the primes 2, 3, 5, and 7 need to be tested:

- 97 is not divisible by 2.
- The digit sum is 16, so it is not divisible by 3.
- The last digit is neither 0 nor 5, so it is not divisible by 5.
- \(97=7\cdot13+6\), so it is not divisible by 7.

Since there is no prime divisor not exceeding the square root, 97 is prime.

### 9.2. Complexity of trial division

If all integers from 2 to \(\lfloor\sqrt n\rfloor\) are tested, the number of trials is \(O(\sqrt n)\). If only prime numbers are tested, there are fewer candidates, but the simple bound \(O(\sqrt n)\) still describes the basic growth rate.

Trial division is suitable for small and medium numbers. For very large integers, the number of trials can be too large; specialized primality testing algorithms are then needed.

### 9.3. Distinguishing primality testing from factorization

The two problems are related but not identical:

- **Primality testing:** only needs to answer whether \(n\) is prime or composite.
- **Factorization:** needs to find all prime factors and their exponents.

Knowing a number is composite does not mean knowing how to factor it. An algorithm can identify a composite number without returning its factors.

## 10. Sieve of Eratosthenes

If all prime numbers not exceeding \(N\) need to be listed, the sieve of Eratosthenes is more efficient than testing each number by trial division.

### 10.1. Idea

1. Write the list of numbers from 2 to \(N\).
2. Choose the smallest unmarked number, starting with 2. That number is prime.
3. Mark the multiples greater than or equal to the square of the chosen number as composite.
4. Move to the next unmarked number.
5. Stop when the current chosen number is greater than \(\sqrt N\).
6. The unmarked numbers are prime.

We start marking from \(p^2\) because multiples smaller than \(p^2\) already have a prime divisor smaller than \(p\) and were marked in an earlier step.

### 10.2. Example with \(N=30\)

Start with the numbers from 2 to 30.

- Choose 2, mark 4, 6, 8, ..., 30.
- Choose the next unmarked number, 3, mark 9, 12, 15, ..., 30.
- The next unmarked number is 5, mark 25 and any remaining multiples not exceeding 30.
- Since \(7>\sqrt{30}\), we can stop.

The remaining prime numbers are:

\[
\boxed{2,3,5,7,11,13,17,19,23,29.}
\]

### 10.3. Sieve pseudocode

~~~text
sieve(N):
    isPrime[0..N] = true
    isPrime[0] = false
    isPrime[1] = false

    p = 2
    while p * p <= N:
        if isPrime[p]:
            multiple = p * p
            while multiple <= N:
                isPrime[multiple] = false
                multiple = multiple + p
        p = p + 1

    return all i where isPrime[i] is true
~~~

The sieve of Eratosthenes has running time:

\[
O(N\log\log N)
\]

and requires memory:

\[
O(N).
\]

It is suitable when generating a table of prime numbers within a known bound or answering many primality queries in the same range.

## 11. Applications in computer science

### 11.1. Public-key cryptography

Some public-key cryptosystems, notably RSA, use two large prime numbers \(p,q\) to form the product:

\[
n=pq.
\]

The product \(n\) is made public in the key, while the prime factors are kept secret. With properly chosen parameters, factoring a sufficiently large semiprime into two prime factors is a computationally hard problem for current classical computers.

Prime factorization therefore plays a role in designing and evaluating cryptosystems. Choosing prime numbers, generating keys, and implementing cryptography require specialized algorithms and security procedures; simply picking two arbitrary primes does not automatically create a secure system.

### 11.2. Computing GCD and simplifying fractions

Factorization or the Euclidean algorithm can find the greatest common divisor to simplify fractions.

Example:

\[
\frac{84}{126}.
\]

We have:

\[
84=2^2\cdot3\cdot7,\qquad
126=2\cdot3^2\cdot7.
\]

Therefore:

\[
\gcd(84,126)=2\cdot3\cdot7=42.
\]

Dividing both numerator and denominator by 42:

\[
\frac{84}{126}=\frac{2}{3}.
\]

In programs, the Euclidean algorithm is usually more efficient than fully factoring both numbers when the goal is only to find the GCD.

### 11.3. Periods and repeating schedules

The least common multiple helps determine when periods repeat together.

For example, two tasks run every 12 seconds and 18 seconds respectively. The earliest time they run together again is:

\[
\operatorname{lcm}(12,18)=36\text{ seconds}.
\]

Prime factorization:

\[
12=2^2\cdot3,\qquad18=2\cdot3^2.
\]

Take the largest exponents:

\[
\operatorname{lcm}(12,18)=2^2\cdot3^2=36.
\]

This is a direct application of prime factorization in scheduling and period synchronization.

### 11.4. Big integer arithmetic

Arithmetic libraries often need to:

- Test primality when generating cryptographic parameters.
- Factor or check factors of integers.
- Compute GCD to simplify and check coprimality.
- Compute modulo to handle operations on large numbers.

Factorization helps understand the structure of an integer and supports selecting suitable algorithms. However, for very large numbers, one must distinguish the mathematical problem from the computational cost of practical algorithms.

## 12. Common misconceptions

**Assuming 1 is a prime number.** A prime number must have exactly two positive divisors; 1 has only one positive divisor.

**Assuming every odd number is prime.** 9, 15, and 21 are odd numbers but are composite.

**Assuming 2 is not prime because it is even.** 2 has exactly two positive divisors, 1 and 2, so it is the only even prime number.

**Stopping trial division before the square root.** Without checking all prime numbers not exceeding \(\sqrt n\), one cannot conclude \(n\) is prime by trial division.

**Forgetting to divide repeatedly by a factor.** For example \(72=2^3\cdot3^2\); dividing only once by 2 and once by 3 will not yield the complete factorization.

**Confusing primality testing with factorization.** Knowing \(n\) is composite is not enough to know its prime factors.

**Thinking the order of factors changes the factorization.** \(2\cdot3\cdot5\) and \(5\cdot2\cdot3\) are the same factorization up to order.

**Using the wrong exponents for GCD and LCM.** GCD takes the minimum exponent; LCM takes the maximum exponent of each prime.

**Assuming \(p_1p_2\cdots p_k+1\) in Euclid's proof is always prime.** That number only needs to have a new prime divisor; it can itself be composite.

## 13. Self-check exercises

**Exercise 1 — Classification.** Among \(1,2,9,17,21,29\), which are prime, which are composite, and which belong to neither category?

**Exercise 2 — Prime divisor.** Explain why every integer \(n>1\) has at least one prime divisor.

**Exercise 3 — Euclid's lemma.** Can we conclude \(7\mid a\) from \(7\mid7\cdot6a\)? Give a counterexample. Next, if \(5\mid6a\), what can be concluded about \(a\) using Euclid's lemma?

**Exercise 4 — Factorization.** Factor the following numbers into products of powers of primes:

\[
180,\qquad 504,\qquad 1001.
\]

**Exercise 5 — Number of divisors.** Compute the number of positive divisors of \(360\), given:

\[
360=2^3\cdot3^2\cdot5.
\]

**Exercise 6 — GCD and LCM.** Compute \(\gcd(84,126)\) and \(\operatorname{lcm}(84,126)\) using prime factorization.

**Exercise 7 — Divisibility.** Given \(a=2^2\cdot3\cdot5\) and \(b=2^3\cdot3^2\cdot5\cdot7\). Determine whether \(a\mid b\) and explain using exponents.

**Exercise 8 — Primality testing.** Use trial division to determine whether 101 is prime. Indicate the range of prime numbers that need to be checked.

**Exercise 9 — Congruences.** Use the digit sum or congruences to determine whether 873 is divisible by 3 and 9.

**Exercise 10 — Sieve of Eratosthenes.** List the prime numbers not exceeding 30 and describe which multiples are marked in each pass of the sieve.

**Exercise 11 — Euclid's proof.** Present the idea of proving there are infinitely many primes and explain why \(N=p_1p_2\cdots p_k+1\) is not necessarily prime.

**Exercise 12 — Period application.** Two tasks repeat every 20 minutes and 30 minutes. After how long will they repeat together for the first time since the start?

**Suggested answers:**

1. 1 is neither prime nor composite; 2, 17, and 29 are prime; 9 and 21 are composite.
2. Choose the smallest positive divisor of \(n\) greater than 1. If this divisor were composite, it would have a smaller divisor greater than 1 that also divides \(n\), a contradiction. Therefore the chosen divisor is prime.
3. We cannot conclude \(7\mid a\): choose \(a=1\), then \(7\mid7\cdot6\) but \(7\nmid1\). For \(5\mid6a\), since \(5\nmid6\), Euclid's lemma forces \(5\mid a\).
4. \(180=2^2\cdot3^2\cdot5\); \(504=2^3\cdot3^2\cdot7\); \(1001=7\cdot11\cdot13\).
5. \(\tau(360)=(3+1)(2+1)(1+1)=24\).
6. \(84=2^2\cdot3\cdot7\), \(126=2\cdot3^2\cdot7\). GCD \(=2\cdot3\cdot7=42\); LCM \(=2^2\cdot3^2\cdot7=252\).
7. Yes. Each exponent in the factorization of \(a\) does not exceed the corresponding exponent of \(b\), so \(a\mid b\).
8. \(\sqrt{101}\approx10.05\). Only 2, 3, 5, and 7 need to be tested. None of them divides 101, so 101 is prime.
9. Digit sum \(8+7+3=18\), divisible by 9 and 3. Therefore 873 is divisible by both 3 and 9.
10. The primes are \(2,3,5,7,11,13,17,19,23,29\). Choose 2, 3, and 5 in turn to mark multiples starting from their squares; after that no primes remain to process since \(7>\sqrt{30}\).
11. Assume there is a finite list of primes and add 1 to their product. A prime divisor of the new number cannot be any number in the list because dividing by each number in the list leaves remainder 1. Therefore the list is incomplete. The new number may be composite, yet it still has a new prime divisor.
12. \(\operatorname{lcm}(20,30)=60\) minutes, i.e., 1 hour.

## 14. Learning conclusion

A prime number is a positive integer greater than 1 with exactly two positive divisors; a composite number is a positive integer greater than 1 with an additional divisor other than 1 and itself; the number 1 belongs to neither category. Euclid's lemma explains how a prime divides a product and is the foundation for proving the uniqueness of factorization.

The fundamental theorem of arithmetic guarantees that every positive integer greater than 1 has a unique factorization into a product of prime powers. From that factorization, we can compute the number of divisors, GCD, LCM, and check divisibility relations. Trial division and the sieve of Eratosthenes provide basic ways to test or list prime numbers.

In computer science, this knowledge supports modular arithmetic, big integer processing, cryptography, simplifying fractions, and period synchronization. When solving problems, clearly identify the number domain under consideration, use the definition of divisibility, check enough required prime divisors, and present factorizations in standard exponential form.
