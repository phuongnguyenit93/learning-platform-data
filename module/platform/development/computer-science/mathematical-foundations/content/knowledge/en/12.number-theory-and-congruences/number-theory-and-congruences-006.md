# Coprime integers and divisibility consequences

In the **Computer Science Mathematical Foundations** module, number theory and congruences provide tools to analyze integer structure, prove the correctness of computations, and build algorithms in modular arithmetic. Two numbers are **coprime** when their greatest common divisor equals `1`. Even though each number may be composite, having no common divisor greater than `1` produces many powerful divisibility rules: cancellation laws, divisibility by products, Bézout's identity, and the existence of modular inverses.

## 1. Greatest common divisor and coprime integers

For two integers `a`, `b` not both equal to `0`, their **greatest common divisor**, denoted `gcd(a, b)` or `GCD(a, b)`, is the largest positive integer that divides both `a` and `b`.

We say `a` and `b` are **coprime** (relatively prime) if:

```text
gcd(a, b) = 1
```

This means `1` is their only positive common divisor. Each individual number does not have to be prime.

Examples:

- `gcd(8, 15) = 1`, so `8` and `15` are coprime.
- `gcd(12, 18) = 6`, so `12` and `18` are not coprime.
- `gcd(9, 28) = 1`, even though both `9` and `28` are composite.
- For any integer `n`, `gcd(1, n) = 1`.

The GCD does not change if the sign of one of the two numbers is flipped: `gcd(a, b) = gcd(|a|, |b|)`. In divisibility examples, we usually consider positive integers so that expressing ordering and multiples is simpler.

## 2. Recognizing two coprime integers

### 2.1. Based on prime factorization

Two positive integers are coprime if and only if they share no common prime factor.

Example:

```text
12 = 2² × 3
25 = 5²
```

The two factorizations have no common prime factor, so `gcd(12, 25) = 1`.

Conversely:

```text
18 = 2 × 3²
30 = 2 × 3 × 5
```

Both contain `2` and `3`, so `gcd(18, 30) = 6`.

Prime factorization is useful for understanding structure, but for large numbers, factoring completely into prime factors can be expensive. To compute GCD, the Euclidean algorithm is usually more efficient.

### 2.2. The Euclidean algorithm

The Euclidean algorithm uses the property:

```text
gcd(a, b) = gcd(b, a mod b), với b ≠ 0
```

Repeat division with remainder until the remainder equals `0`. The last non-zero number is the GCD.

Example computing `gcd(252, 105)`:

```text
252 = 2 × 105 + 42
105 = 2 × 42  + 21
42  = 2 × 21  + 0

gcd(252, 105) = 21
```

Since the result equals `21`, the two numbers `252` and `105` are not coprime.

With `gcd(35, 12)`:

```text
35 = 2 × 12 + 11
12 = 1 × 11 + 1
11 = 11 × 1 + 0

gcd(35, 12) = 1
```

Thus `35` and `12` are coprime.

The Euclidean algorithm has a running time of `O(log min(a, b))` divisions in the standard arithmetic model; the number of divisions grows slowly with the size of the input. If counting bit cost for very large integers, the cost of big-integer division must also be considered.

## 3. Bézout's identity

A foundational result of arithmetic is **Bézout's identity**: for two integers `a`, `b` not both equal to `0`, there exist integers `x`, `y` such that:

```text
ax + by = gcd(a, b)
```

In particular, `a` and `b` are coprime if and only if there exist `x`, `y ∈ ℤ` satisfying:

```text
ax + by = 1
```

Example with `35` and `12`, from the divisions of the Euclidean algorithm:

```text
1 = 12 - 1 × 11
  = 12 - (35 - 2 × 12)
  = 3 × 12 - 35
```

Therefore:

```text
(-1) × 35 + 3 × 12 = 1
```

We have expressed `1` as an integer linear combination of `35` and `12`, confirming that they are coprime.

The extended Euclidean algorithm finds both `gcd(a, b)` and the coefficients `x`, `y`. These coefficients can be negative; that is completely valid because they are integers.

## 4. Generalized Euclid's lemma and cancellation law

The most important consequence of coprimality is:

**Lemma:** If `gcd(a, b) = 1` and `a | bc`, then `a | c`.

Here `a | z` means there exists an integer `k` such that `z = ak`.

### 4.1. Proof using Bézout's identity

Since `gcd(a, b) = 1`, by Bézout's identity there exist `x`, `y ∈ ℤ` such that:

```text
ax + by = 1
```

Multiply both sides by `c`:

```text
acx + bcy = c
```

We know `a | bc`, so `bc = ak` for some integer `k`. Thus `bcy = aky` is divisible by `a`; clearly `acx` is also divisible by `a`. The sum of two numbers both divisible by `a` is still divisible by `a`, implying `a | c`.

The condition `gcd(a, b) = 1` is essential. If this condition is dropped, the conclusion can be false. For example `a = 6`, `b = 4`, `c = 3`: `6 | 4 × 3` is true, but `6 | 3` is false.

### 4.2. Cancellation law

From the lemma, if `gcd(a, c) = 1` and `a | bc`, we can cancel the factor `c` to deduce `a | b`.

For example, `7 | 5b` and `gcd(7, 5) = 1`, then `7 | b`.

Do not cancel an arbitrary factor without first checking the coprimality condition. For example `6 | 4 × 3` does not allow concluding `6 | 3`, because `gcd(6, 4) ≠ 1`.

### 4.3. Case where the divisor is prime

If `p` is prime and `p | ab`, then:

```text
p | a  hoặc  p | b
```

This is the familiar form of Euclid's lemma. Since `p` is prime, if `p` does not divide `a` then `gcd(p, a) = 1`; applying the generalized lemma with `p | ab`, we deduce `p | b`.

## 5. Two coprime numbers dividing the same number

If `a` and `b` are coprime, and both divide `n`, then the product `ab` also divides `n`:

```text
gcd(a, b) = 1, a | n, b | n  ⇒  ab | n
```

**Proof:** Since `a | n`, write `n = ak`. Because `b | n`, we have `b | ak`. Since `gcd(a, b) = 1`, by Euclid's lemma it follows that `b | k`. Writing `k = bm`, we get:

```text
n = ak = a(bm) = abm
```

Thus `ab | n`.

For example, if an integer `n` is divisible by both `8` and `15`, since `gcd(8, 15) = 1`, we conclude `120 | n`.

The coprimality condition cannot be omitted. For instance `6` and `8` both divide `24`, yet the product `48` does not divide `24`.

### 5.1. Divisibility by each factor and divisibility by the product

For coprime `a`, `b`, we have the equivalence:

```text
ab | n  ⇔  (a | n và b | n)
```

The left-to-right direction holds for all `a`, `b`: if `n = abk`, then `n` is divisible by both `a` and `b`. The converse requires the condition `gcd(a, b) = 1` as proved above.

## 6. Other consequences concerning GCD

### 6.1. Product with a coprime number

If `gcd(a, b) = 1` and `gcd(a, c) = 1`, then:

```text
gcd(a, bc) = 1
```

One way to see this is: no prime divides both `a` and `b`, and no prime divides both `a` and `c`; therefore no prime is a common divisor of `a` and `bc`.

For example, `gcd(14, 9) = 1` and `gcd(14, 25) = 1`, so `gcd(14, 9 × 25) = 1`.

### 6.2. Powers remain coprime

If `gcd(a, b) = 1` and `k ≥ 1`, then:

```text
gcd(a, b^k) = 1
```

Because every prime divisor of `b^k` is also a prime divisor of `b`; no new common prime divisor with `a` can appear.

### 6.3. GCD with a product

For positive integers, we have the formula:

```text
gcd(a, bc) = gcd(a, b) × gcd(a / gcd(a,b), c)
```

In this expression, `a / gcd(a,b)` is an integer. The formula shows that when `a` and `b` are already coprime, it simplifies to `gcd(a, bc) = gcd(a, c)`.

For example, since `gcd(7, 10) = 1`, we have `gcd(7, 10 × 9) = gcd(7, 9) = 1`.

## 7. Modular inverses

For a positive integer `m`, two integers `a` and `m` are coprime if and only if there exists an integer `x` such that:

```text
ax ≡ 1 (mod m)
```

`x` is called a **multiplicative inverse** of `a` modulo `m`.

### 7.1. Why is the condition coprimality?

We have:

```text
ax ≡ 1 (mod m)
⇔ ax - 1 chia hết cho m
⇔ tồn tại y ∈ ℤ sao cho ax - my = 1
```

This is precisely Bézout's identity for `a` and `m`. Therefore a solution `x` exists if and only if `gcd(a, m) = 1`.

### 7.2. Example of finding an inverse

We already had:

```text
(-1) × 35 + 3 × 12 = 1
```

Considering modulo `12`, we obtain:

```text
(-1) × 35 ≡ 1 (mod 12)
```

Since `-35 ≡ 1 (mod 12)`, the inverse of `35` modulo `12` is `11`:

```text
35 × 11 = 385 ≡ 1 (mod 12)
```

In fact, `35 ≡ 11 (mod 12)` and `11 × 11 = 121 ≡ 1 (mod 12)`.

Modular inverses are used in solving congruence equations, the RSA algorithm, and cryptographic protocols. In RSA, choosing distinct prime numbers produces moduli and exponents satisfying the coprimality condition to construct an invertible transformation.

## 8. Connection to the Chinese Remainder Theorem

Given two coprime positive moduli `m`, `n`. For any integers `a`, `b`, the system of congruences:

```text
x ≡ a (mod m)
x ≡ b (mod n)
```

has a solution, and the solution is unique modulo `mn`.

The condition `gcd(m, n) = 1` ensures the two moduli have no common divisor greater than `1`. The Chinese Remainder Theorem allows combining two congruence conditions into a single unique residue class modulo the product. For multiple pairwise coprime moduli, the result extends analogously.

Example, solve the system:

```text
x ≡ 2 (mod 3)
x ≡ 3 (mod 5)
```

The moduli `3` and `5` are coprime. The numbers congruent to `2` modulo `3` are `2, 5, 8, 11, 14, ...`; among them `8 ≡ 3 (mod 5)`. Thus the solution is:

```text
x ≡ 8 (mod 15)
```

All integer solutions have the form `x = 8 + 15k` with `k ∈ ℤ`.

## 9. Easily confused statements

| Statement | When is it true? |
|---|---|
| `gcd(a,b)=1` and `a|bc` implies `a|c` | Always true |
| `a|bc` implies `a|b` | Not true in general; additionally needs `gcd(a,c)=1` |
| `a|n` and `b|n` implies `ab|n` | Needs `gcd(a,b)=1` |
| `ab|n` implies `a|n` and `b|n` | Always true |
| `gcd(a,b)=1` means `a` or `b` is prime | False; example `8` and `15` |
| `gcd(a,m)=1` guarantees `a` has an inverse modulo `m` | True for `m > 0` |

In particular, "coprime" is a relation between two numbers, not a claim that each number is prime.

## 10. Applications in computer science

**Modular arithmetic and cryptography.** A modular inverse exists only when the number to invert is coprime to the modulus. The extended Euclidean algorithm finds the inverse without testing every value sequentially.

**Decomposed computation and combining results.** When two moduli are coprime, the Chinese Remainder Theorem allows representing a value by several smaller remainders, then recovering the residue class modulo the product.

**Simplifying fractions.** For a fraction `a/b`, divide both numerator and denominator by `gcd(a,b)` to reduce to lowest terms. The simplified numerator and denominator are coprime; this is also the condition for representing a reduced fraction with a positive denominator.

**Verifying divisibility.** Euclid's lemma helps deduce that if a factor is coprime to one coefficient, it must divide the other factor. This is a common technique in proving arithmetic algorithms and analyzing the correctness of transformations.

## 11. Problem-solving procedure

When encountering a problem on coprime integers and divisibility, follow this sequence:

1. Clearly determine whether the numbers are integers or positive integers and what divisibility conditions are considered.
2. Compute or prove `gcd(a,b)=1`; use the Euclidean algorithm if needed.
3. If Bézout coefficients or a modular inverse are needed, use extended Euclid.
4. If the form `a | bc` appears, check whether `gcd(a,b)=1` or `gcd(a,c)=1` to apply the cancellation law to the correct factor.
5. If multiple numbers divide the same number, conclude that the product divides it only after proving the factors are pairwise coprime as required.
6. Verify the conclusion by division or congruence on concrete examples; examples are only for checking, not a substitute for a general proof.

## 12. Common mistakes

1. **Equating two coprime numbers with two prime numbers:** `8` and `15` are an example showing two composite numbers can still be coprime.
2. **Canceling a factor without the condition:** from `a | bc` one cannot automatically deduce `a | c`; `gcd(a,b)=1` is required.
3. **Combining divisibility conditions without coprimality:** `a|n` and `b|n` are not enough to conclude `ab|n`.
4. **Confusing the direction of implication:** `ab|n` always implies `a|n`, `b|n`; the converse needs an additional condition.
5. **Using wrong Bézout coefficients:** one must accurately verify `ax + by = gcd(a,b)`; coefficients can be negative.
6. **Searching for an inverse when GCD is not 1:** if `gcd(a,m) ≠ 1`, no inverse of `a` modulo `m` exists.
7. **Forgetting the positive modulus condition:** writing residue classes and inverses usually assumes `m > 0`.
8. **Using factorization for very large numbers without considering cost:** the Euclidean algorithm is usually a more suitable tool to compute GCD.

## 13. Self-check

1. Are `8` and `15` coprime? Yes, because `gcd(8,15)=1`.
2. If `gcd(a,b)=1` and `a|bc`, what conclusion is true? `a|c`, by the generalized Euclid's lemma.
3. If `gcd(6,8) ≠ 1`, are `6|n` and `8|n` enough to deduce `48|n`? No; take `n=24` as a counterexample.
4. What is the form of Bézout's identity for two coprime numbers? `ax + by = 1` with `x,y ∈ ℤ`.
5. When does `a` have an inverse modulo `m`? When `gcd(a,m)=1` and `m>0`.
6. Why do `gcd(a,b)=1` and `gcd(a,c)=1` imply `gcd(a,bc)=1`? Because no prime factor of `a` appears in `b` or `c`.
7. If `a` and `b` are coprime, and both divide `n`, what is the conclusion? `ab|n`.
8. What role do two coprime moduli play in the Chinese Remainder Theorem? They ensure the system of congruences has a unique solution modulo the product of the two moduli.

Coprimality is the condition that governs canceling and combining factors in divisibility relations. Combine GCD, Bézout's identity, and Euclid's lemma for well-founded reasoning; whenever you want to cancel a factor or move from divisibility by individual parts to divisibility by a product, check the coprimality condition first.
