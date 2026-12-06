# Fermat's little theorem, Euler's theorem, and hypotheses

In modular arithmetic, powers of a number can have very large values, yet their remainders often follow much simpler patterns. Two important results that help reduce exponents are **Fermat's little theorem** and **Euler's theorem**. They allow replacing a large exponent with an exponent related to a prime number or Euler's totient function of the modulus.

The two theorems have similar forms, but their applicability conditions differ. Fermat's little theorem uses a prime modulus; Euler's theorem extends the result to any positive integer modulus when the base is coprime to the modulus. If this condition is ignored, the reduction can yield a wrong result.

In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, number theory and congruences provide tools to analyze integer properties, prove algorithms, and model modular computations. This lesson belongs to the chapter **Number Theory and Modular Arithmetic**, focusing on the statements, meaning, proofs, and hypotheses of the two theorems, along with applications in computing modular exponentiation and finding modular inverses.

After this lesson, you can:

- Correctly state Fermat's little theorem and Euler's theorem.
- Compute Euler's totient function `φ(n)` from the definition or prime factorization.
- Explain why Euler's theorem implies Fermat's little theorem when the modulus is prime.
- Check the coprimality condition before applying the theorems.
- Reduce exponents in modular exponentiation computations.
- Use the theorems to find modular inverses and understand the limitations of the Fermat primality test.

## 1. Review of modular congruence

For integers a, b and a positive integer n, we say a **is congruent to b modulo n** if n divides the difference `a−b`. Denoted:

\[
a\equiv b\pmod n
\quad\Longleftrightarrow\quad
n\mid(a-b).
\]

Example:

\[
29\equiv5\pmod{12},
\]

because `29−5=24` is divisible by 12. Congruence can be understood as two numbers having the same remainder when divided by n.

We can add, subtract, and multiply both sides of a congruence:

\[
a\equiv b\pmod n
\Rightarrow a+c\equiv b+c\pmod n,
\]

\[
a\equiv b\pmod n
\Rightarrow ac\equiv bc\pmod n.
\]

If `a≡b (mod n)`, then for a positive integer k:

\[
a^k\equiv b^k\pmod n.
\]

These properties allow reducing intermediate results after each multiplication when computing modular exponentiation.

### Why is the coprimality condition needed when simplifying?

It is not always permissible to divide both sides of a congruence by the same number. If `c` has an inverse modulo n, i.e., `gcd(c,n)=1`, then from:

\[
ca\equiv cb\pmod n
\]

we deduce `a≡b (mod n)`. If c is not coprime to n, this cancellation may be invalid.

Example modulo 8:

\[
2\cdot1\equiv2\cdot5\pmod8,
\]

because 2 and 10 are congruent modulo 8. However `1` is not congruent to `5` modulo 8. We cannot cancel the factor 2 because `gcd(2,8)=2`, which does not equal 1.

The coprimality condition appears in Euler's theorem and in the proof of Fermat's little theorem.

## 2. Euler's totient function

For a positive integer n, **Euler's totient function** `φ(n)` is the count of integers in the interval from 1 to n that are coprime to n:

\[
\boxed{\varphi(n)=\left|\{k\in\mathbb Z\mid1\le k\le n,\ \gcd(k,n)=1\}\right|.}
\]

For example, with `n=10`, the numbers from 1 to 10 coprime to 10 are:

\[
1,3,7,9.
\]

Therefore `φ(10)=4`.

With `n=12`, the numbers coprime to 12 are:

\[
1,5,7,11,
\]

so `φ(12)=4`.

The number 1 is always coprime to every positive integer n. If p is prime, then every number from 1 to p−1 is coprime to p, therefore:

\[
\boxed{\varphi(p)=p-1\quad\text{when p is prime}.}
\]

### Formula for computing φ(n) via prime factorization

If n is factored into distinct prime factors:

\[
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k},
\]

then:

\[
\boxed{\varphi(n)=n\prod_{i=1}^{k}\left(1-\frac1{p_i}\right).}
\]

Each distinct prime factor is taken only once in the product, without repeating according to its exponent.

For example, `12=2²·3`, therefore:

\[
\varphi(12)=12\left(1-\frac12\right)\left(1-\frac13\right)
=12\cdot\frac12\cdot\frac23=4.
\]

For `n=18=2·3²`:

\[
\varphi(18)=18\left(1-\frac12\right)\left(1-\frac13\right)=6.
\]

The numbers from 1 to 18 coprime to 18 are `1,5,7,11,13,17`, which is indeed six numbers.

### Some basic properties

For positive integers m,n:

- If p is prime, then `φ(p)=p−1`.
- If p is prime and `k≥1`, then `φ(p^k)=p^k−p^{k−1}=p^k(1−1/p)`.
- If `gcd(m,n)=1`, then `φ(mn)=φ(m)φ(n)`.
- For `n>1`, `φ(n)` is a positive integer and `φ(n)≤n−1`.

For example, `φ(5·7)=φ(5)φ(7)=4·6=24` because 5 and 7 are coprime.

## 3. Fermat's little theorem

**Fermat's little theorem** states that if p is a prime number and a is an integer not divisible by p, then:

\[
\boxed{a^{p-1}\equiv1\pmod p.}
\]

The condition `p∤a` is equivalent to `gcd(a,p)=1` when p is prime.

An equivalent form commonly used is:

\[
\boxed{a^p\equiv a\pmod p}
\]

for every integer a when p is prime. This form does not need to assume `p∤a`, because if p divides a then both sides are congruent to 0 modulo p.

### Example: computing `7^12 mod 13`

Since 13 is prime and `gcd(7,13)=1`, Fermat's little theorem gives:

\[
7^{12}\equiv1\pmod{13}.
\]

Therefore the remainder of `7^12` when divided by 13 is 1, without needing to compute the very large power value.

### Example: reducing the exponent

Compute `3^100 mod 7`. Since 7 is prime and 3 is not divisible by 7:

\[
3^6\equiv1\pmod7.
\]

We divide the exponent:

\[
100=6\cdot16+4.
\]

It follows that:

\[
3^{100}=\left(3^6\right)^{16}3^4
\equiv1^{16}\cdot81
\equiv4\pmod7.
\]

Thus:

\[
\boxed{3^{100}\equiv4\pmod7.}
\]

We only need to compute the power with the remainder exponent 4 after reducing the exponent by the period 6.

## 4. Why is Fermat's little theorem true?

Suppose p is prime and `p∤a`. Consider the non-zero remainders modulo p:

\[
1,2,3,\ldots,p-1.
\]

Multiply each number by a and take the remainder modulo p, obtaining:

\[
a,2a,3a,\ldots,(p-1)a\pmod p.
\]

No element in the new sequence has remainder 0, because p does not divide a and p does not divide `1,...,p−1`.

The new remainders are also pairwise distinct. Indeed, if:

\[
ia\equiv ja\pmod p,
\]

then `p|a(i−j)`. Since p is prime and `p∤a`, it follows that `p|(i−j)`. But i and j lie in the range from 1 to p−1, so that can only happen when `i=j`.

Since there are exactly p−1 non-zero remainders and they are pairwise distinct, the new sequence is simply a permutation of `1,2,...,p−1`. Multiplying all elements modulo p:

\[
a^{p-1}(p-1)!
\equiv(p-1)!\pmod p.
\]

Since no number from 1 to p−1 is divisible by p, `(p−1)!` is coprime to p and can be canceled from the congruence. We obtain:

\[
a^{p-1}\equiv1\pmod p.
\]

That is Fermat's little theorem.

## 5. Euler's theorem

Euler's theorem extends Fermat's little theorem to composite moduli.

**Euler's Theorem:** For a positive integer n and an integer a satisfying:

\[
\gcd(a,n)=1,
\]

we have:

\[
\boxed{a^{\varphi(n)}\equiv1\pmod n.}
\]

In this statement:

- n is a positive integer greater than 1 in standard applications.
- `φ(n)` is the number of residue classes coprime to n.
- The condition `gcd(a,n)=1` is mandatory to apply the conclusion.

Unlike Fermat's little theorem, n in Euler's theorem does not need to be prime. However, if n is composite, a must be coprime to n.

### Example: computing `2^100 mod 15`

We have:

\[
\gcd(2,15)=1.
\]

Since `15=3·5`, we get:

\[
\varphi(15)=15\left(1-\frac13\right)\left(1-\frac15\right)=8.
\]

By Euler's theorem:

\[
2^8\equiv1\pmod{15}.
\]

Since `100=8·12+4`, we have:

\[
2^{100}\equiv(2^8)^{12}2^4
\equiv1^{12}\cdot16
\equiv1\pmod{15}.
\]

Thus:

\[
\boxed{2^{100}\equiv1\pmod{15}.}
\]

### Example: computing `5^20 mod 12`

We have `gcd(5,12)=1` and `φ(12)=4`. Therefore:

\[
5^4\equiv1\pmod{12}.
\]

Since `20=4·5`, we have:

\[
5^{20}\equiv(5^4)^5\equiv1\pmod{12}.
\]

## 6. Why is Euler's theorem true?

Consider the integers in the range from 1 to n that are coprime to n. Choose a system of representatives of the reduced residue classes:

\[
r_1,r_2,\ldots,r_{\varphi(n)}.
\]

Each `r_i` is coprime to n and represents a distinct residue class that has an inverse modulo n.

Since `gcd(a,n)=1`, multiplying each element by a and taking the remainder modulo n produces a permutation of the reduced residue classes. We can explain:

- If `ar_i≡ar_j (mod n)`, since a has an inverse modulo n, it follows that `r_i≡r_j (mod n)`.
- Since the r_i represent distinct residue classes, it follows that `i=j`.
- Each `ar_i` remains coprime to n because both a and r_i are coprime to n.

Thus the remainders `ar₁,...,ar_{φ(n)}` form the same set of reduced residue classes, only in a different order. Multiplying all the congruences:

\[
a^{\varphi(n)}\prod_{i=1}^{\varphi(n)}r_i
\equiv
\prod_{i=1}^{\varphi(n)}r_i\pmod n.
\]

The product of the r_i is coprime to n, so it can be canceled from the congruence. Result:

\[
a^{\varphi(n)}\equiv1\pmod n.
\]

That is Euler's theorem.

## 7. Fermat's little theorem as a special case of Euler's theorem

If p is prime, the numbers `1,2,...,p−1` are all coprime to p. Therefore:

\[
\varphi(p)=p-1.
\]

Euler's theorem gives:

\[
\gcd(a,p)=1
\Rightarrow a^{\varphi(p)}\equiv1\pmod p.
\]

Substituting `φ(p)=p−1`, we obtain:

\[
a^{p-1}\equiv1\pmod p,
\]

which is Fermat's little theorem.

| Feature | Fermat's little theorem | Euler's theorem |
|---|---|---|
| Modulus | p is prime | n is a positive integer greater than 1, may be composite |
| Base condition | `p∤a` | `gcd(a,n)=1` |
| Exponent | `p−1` | `φ(n)` |
| Conclusion | `a^(p−1)≡1 (mod p)` | `a^φ(n)≡1 (mod n)` |
| Relationship | Special case when the modulus is prime | More general result |

When the modulus is prime, Fermat's little theorem is usually simpler because there is no need to compute the totient function. When the modulus is composite, Euler's theorem is the appropriate tool once the base has been checked to be coprime to the modulus.

## 8. Applicability conditions and counterexamples

The hypotheses of a theorem are a part that must not be skipped when using exponent reduction formulas.

### Fermat's little theorem requires a prime modulus

One cannot replace p with an arbitrary composite number in the formula `a^(p−1)≡1 (mod p)`.

For example, take modulus 9 and base 2. The number 9 is not prime, even though `gcd(2,9)=1`:

\[
2^{9-1}=2^8=256\equiv4\pmod9,
\]

which is not congruent to 1. Here we can use Euler's theorem with `φ(9)=6`, rather than using Fermat's little theorem with exponent 8.

### Fermat's little theorem in the p−1 exponent form requires p not dividing a

If `p|a`, then `a≡0 (mod p)`. Then `a^(p−1)≡0 (mod p)` for prime p greater than 1, not 1.

For example, with `a=5`, `p=5`:

\[
5^4\equiv0\pmod5.
\]

The form `a^p≡a (mod p)` still holds in this case, but the two statements must not be confused.

### Euler's theorem requires gcd(a,n)=1

For example, take `a=2`, `n=8`. We have:

\[
\gcd(2,8)=2\ne1,\qquad \varphi(8)=4.
\]

However:

\[
2^{\varphi(8)}=2^4=16\equiv0\pmod8,
\]

which is not congruent to 1. Because the coprimality condition is not satisfied, we cannot apply Euler's theorem.

### Failing the condition does not mean the opposite conclusion always holds

If the base is not coprime to the modulus, that only means Euler's theorem provides no conclusion. One must not deduce that every power in this case differs from 1; one must compute directly or use another property suited to the problem.

## 9. Finding modular inverses using the two theorems

For an integer a and modulus n, a number x is a **modular inverse** of a if:

\[
ax\equiv1\pmod n.
\]

A modular inverse exists if and only if:

\[
\gcd(a,n)=1.
\]

### Using Euler's theorem

If `gcd(a,n)=1`, Euler's theorem gives:

\[
a^{\varphi(n)}\equiv1\pmod n.
\]

Therefore:

\[
a\cdot a^{\varphi(n)-1}\equiv1\pmod n.
\]

Thus an inverse of a modulo n is:

\[
\boxed{a^{-1}\equiv a^{\varphi(n)-1}\pmod n.}
\]

Here `a⁻¹` denotes the modular inverse, not the reciprocal in real numbers.

For example, find the inverse of 3 modulo 10. We have `gcd(3,10)=1`, `φ(10)=4`. Therefore:

\[
3^{-1}\equiv3^{3}=27\equiv7\pmod{10}.
\]

Check: `3·7=21≡1 (mod 10)`.

### Using Fermat's little theorem when the modulus is prime

If p is prime and `p∤a`, then:

\[
a^{p-1}\equiv1\pmod p.
\]

It follows that:

\[
\boxed{a^{-1}\equiv a^{p-2}\pmod p.}
\]

For example, the inverse of 3 modulo 7 is:

\[
3^{7-2}=3^5=243\equiv5\pmod7.
\]

Check `3·5=15≡1 (mod 7)`.

In implementations, the extended Euclidean algorithm is usually an efficient way to compute inverses and applies directly to composite moduli when the GCD equals 1. The exponentiation formula is a way to derive the inverse from the theorems; it is not always the optimal way to compute it.

## 10. Efficient modular exponentiation

When the exponent is large, one should not compute `a^k` directly and then take the remainder. Intermediate values can have millions of digits. Instead, reduce modulo n after each multiplication and use **binary exponentiation**.

The idea relies on:

\[
a^{2k}=(a^k)^2,\qquad
a^{2k+1}=a(a^k)^2.
\]

Each step nearly halves the exponent, so only `O(log k)` modular multiplications are needed.

```text
modPow(a, k, n):
    result = 1
    a = a mod n

    while k > 0:
        if k is odd:
            result = (result * a) mod n
        a = (a * a) mod n
        k = floor(k / 2)

    return result
```

This function computes `a^k mod n` for a non-negative integer exponent k and a positive modulus n. It does not require n to be prime or `gcd(a,n)=1`; the algorithm simply computes the exact remainder. Fermat's little theorem and Euler's theorem are tools that can be used beforehand to reduce the exponent when conditions are appropriate.

For example, to compute `3^100 mod 7`, we can use Fermat's little theorem to reduce the exponent 100 to 4, then compute `3^4 mod 7`; or use binary exponentiation directly. Both ways yield remainder 4.

## 11. Applications and limitations in primality testing

Fermat's little theorem gives a necessary condition for prime numbers: if p is prime and `gcd(a,p)=1`, then:

\[
a^{p-1}\equiv1\pmod p.
\]

Therefore, if an integer n is greater than 1 and there is a base a coprime to n such that:

\[
a^{n-1}\not\equiv1\pmod n,
\]

then n is definitely composite. Such a base a is then a **Fermat witness** for the compositeness of n.

However, the converse is not true: a composite number can still pass the test for one or more bases. For example, 341 is composite (`341=11·31`), yet:

\[
2^{10}=1024\equiv1\pmod{341}.
\]

Since `340=10·34`, it follows that `2^340≡1 (mod 341)`. Therefore the Fermat test with base 2 alone fails to detect that 341 is composite.

There are even composite Carmichael numbers that satisfy Fermat's congruence for every base coprime to them. The number 561 is the smallest example. Therefore, the Fermat test can prove a candidate is composite when a witness is found, but passing the test does not prove the candidate is prime.

In cryptographic applications, Euler's theorem is also the foundation of modular exponentiation computations. For instance, in RSA, the totient of the modulus is used to construct encryption and decryption exponents so that they are inverses modulo `φ(n)`. A full proof of RSA correctness also requires handling cases where the message is not coprime to the modulus, usually using the Chinese Remainder Theorem; one cannot simply invoke Euler's theorem for every message while ignoring the condition `gcd(a,n)=1`.

## 12. Procedure for selecting and applying the theorems

When encountering a modular exponentiation expression, check in order:

1. **Identify the modulus:** is the modulus n prime?
2. **Check the base:** compute `gcd(a,n)` or check `p∤a` if n is prime.
3. **Choose the theorem:** if n=p is prime and `p∤a`, use Fermat's little theorem; if n is arbitrary and `gcd(a,n)=1`, use Euler's theorem.
4. **Compute the cycle exponent:** use `p−1` or `φ(n)` according to the chosen theorem.
5. **Reduce the exponent:** write `k=q·m+r`, where m is a valid period, then replace `a^k` by `a^r` modulo the modulus.
6. **Compute the remainder:** use modular multiplication or binary exponentiation to avoid overly large intermediate numbers.
7. **Verify conditions:** do not use the conclusion `a^m≡1` if the theorem's hypotheses have not been satisfied.

| Situation | Appropriate tool |
|---|---|
| Prime modulus p, `p∤a` | Fermat's little theorem: `a^(p−1)≡1 (mod p)` |
| Arbitrary modulus n, `gcd(a,n)=1` | Euler's theorem: `a^φ(n)≡1 (mod n)` |
| Need inverse modulo prime p, p does not divide a | `a^(p−2) mod p` |
| Need inverse modulo arbitrary n, gcd equals 1 | Euler's theorem or extended Euclid |
| No coprimality condition | Do not blindly apply Fermat/Euler; use direct modular exponentiation or another theorem |

## 13. Common mistakes

- **Using Fermat's little theorem with a composite modulus:** the condition requires p to be prime.
- **Using exponent p−1 when p divides a:** the form `a^(p−1)≡1` requires `p∤a`.
- **Using Euler's theorem without checking GCD:** `gcd(a,n)=1` must hold.
- **Confusing `φ(n)` with `n−1`:** the formula `φ(n)=n−1` holds only when n is prime.
- **Computing φ(n) by multiplying all repeated factors:** the formula takes each distinct prime factor only once.
- **Reducing exponents by an unproven period:** only replace exponents using `p−1` or `φ(n)` after the corresponding condition has been verified.
- **Canceling a factor in a congruence without an inverse:** cancellation requires the factor to be coprime to the modulus.
- **Assuming passing the Fermat test proves primality:** pseudoprimes and Carmichael numbers can pass the test.
- **Confusing Fermat's little theorem with Fermat's last theorem:** these are two different results.
- **Computing powers directly for large exponents:** reduce modulo after each multiplication or use binary exponentiation.

## 14. Self-check exercises

**Exercise 1 – Computing the totient function.** Compute `φ(9)`, `φ(20)`, and `φ(35)` using the prime factorization formula. Verify one result by listing the numbers coprime to the modulus.

**Exercise 2 – Fermat's little theorem.** Compute `2^100 mod 13` using Fermat's little theorem. Explicitly state why reducing the exponent modulo 12 is permitted.

**Exercise 3 – Euler's theorem.** Compute `7^100 mod 20`. Before applying Euler's theorem, check `gcd(7,20)` and compute `φ(20)`.

**Exercise 4 – Checking hypotheses.** Consider `a=6`, `n=15`. Can Euler's theorem be applied to conclude `6^φ(15)≡1 (mod 15)`? Explain using GCD and directly compute the remainder to verify.

**Exercise 5 – Composite modulus counterexample.** Compute `2^8 mod 9`. What does the result show if Fermat's little theorem is mistakenly used with modulus 9?

**Exercise 6 – Modular inverse.** Use Fermat's little theorem to find the inverse of 5 modulo 11. Check by modular multiplication.

**Exercise 7 – Composite modulus inverse.** Use Euler's theorem to find the inverse of 7 modulo 15. Compute `φ(15)` and check the result.

**Exercise 8 – Fermat test.** Explain why `2^340≡1 (mod 341)` does not prove 341 is prime. Factor 341 into a product of two integers greater than 1.

**Synthesis exercise:** A program needs to compute `a^k mod n` where k can be very large. Design a procedure that checks conditions to choose Fermat's little theorem or Euler's theorem to reduce the exponent; if the conditions are not satisfied, the program must still compute correctly using binary exponentiation. Write pseudocode showing the branches checking whether `n` is prime, `gcd(a,n)=1`, how to compute `φ(n)` when appropriate, and the final remainder verification step.

Fermat's little theorem and Euler's theorem both reduce modular exponentiation using a cyclic exponent, but each theorem has its own hypotheses. Check the modulus and GCD before using the conclusion; if the conditions do not hold, switch to an appropriate remainder computation method instead of applying formulas out of habit.
