# Modular Multiplicative Inverse and Existence Condition

## Learning Objectives

In **Number-Theoretic Algorithms**, the **modular multiplicative inverse** is the tool used to solve congruence equations, perform valid "division" in modular arithmetic, construct modular combinatorial formulas, and combine solutions via the Chinese Remainder Theorem.

However, **not every number has a modular inverse**. For a positive integer modulus `m≥2`, an integer `a` has a modular inverse modulo `m` **if and only if**:

\[
\boxed{\gcd(a,m)=1}.
\]

This is the central theme of this lesson: never "divide both sides by `a`" in a congruence without checking this condition first.

After this lesson, you will be able to:

1. Define and verify modular inverses, distinguishing an inverse from an ordinary remainder.
2. Prove the necessary and sufficient condition `gcd(a,m)=1` using **Bézout's theorem**.
3. Use the **extended Euclidean algorithm** to find an inverse for any modulus `m≥2` when it exists.
4. Use **Fermat's little theorem** to compute inverses via fast exponentiation when the modulus is **prime** and `a\not\equiv0\pmod p`.
5. Understand the role of Euler's theorem, the difference between prime and composite moduli, and the hazard of incorrect "modular division."
6. Solve the linear congruence `ax\equiv b\pmod m`: check `gcd(a,m)\mid b` and describe **all solutions**.
7. Handle negative `a`, `a` larger than the modulus, `a=0`, `m=1`, `m=0`, and integer overflow.
8. Write a **Java 17+** program with `BigInteger`, verify formulas, and output exact results.
9. Apply modular inverses to modular combinatorics, multi-query problems, and the Chinese Remainder Theorem.
10. Design independent verification via brute-force search on small moduli.

---

## 1. Modular Arithmetic: Definitions to Distinguish

For a positive integer modulus `m`, two integers `a` and `b` are **congruent modulo `m`** if their difference is divisible by `m`:

\[
a\equiv b\pmod m
\quad\Longleftrightarrow\quad
m\mid(a-b).
\]

Example:

\[
17\equiv5\pmod{12}
\]

because `17-5=12` is divisible by `12`.

The congruence class of `a` is the set of all integers of the form `a+km` with `k` an integer. In algorithm problems, we typically use the **canonical representative** in the range:

\[
0,1,\ldots,m-1.
\]

### 1.1. Modular Addition and Multiplication

If:

\[
a\equiv a'\pmod m,\quad b\equiv b'\pmod m,
\]

then:

\[
a+b\equiv a'+b'\pmod m,
\]

\[
ab\equiv a'b'\pmod m.
\]

Thus addition, subtraction, and multiplication of two congruence classes can be computed using their representatives followed by taking the remainder.

**There is no analogous rule for arbitrary division.** To divide by `a`, you must first prove that `a` has a **multiplicative inverse** modulo `m`.

### 1.2. Definition of Modular Inverse

An integer `x` is a **modular inverse modulo `m`** of `a` if:

\[
\boxed{ax\equiv1\pmod m.}
\]

Notation:

\[
x\equiv a^{-1}\pmod m.
\]

Example:

\[
3\cdot4=12\equiv1\pmod{11},
\]

so:

\[
\boxed{3^{-1}\equiv4\pmod{11}}.
\]

A specific inverse can be written in many congruent forms:

```text
4, 15, -7, 26, ...
```

all are inverses of `3` modulo `11`, because they all belong to the congruence class of `4`. When asked to "find the inverse," a program typically returns **the unique canonical representative** in `0..m-1`.

### 1.3. An Inverse Is Not an Additive Opposite

The **additive opposite** of `a` is `−a`, satisfying:

\[
a+(-a)\equiv0\pmod m.
\]

The **multiplicative inverse** of `a` is `x`, satisfying:

\[
ax\equiv1\pmod m.
\]

These are two distinct concepts. For example, modulo `11`, the additive opposite of `3` is `8`, whereas the multiplicative inverse of `3` is `4`.

### 1.4. An Inverse Is Also Not Integer Division

In ordinary integers, `1/3` is not an integer. Modulo `11`, however, `3^{-1}` exists and equals `4`. Therefore:

\[
\frac{5}{3}\pmod{11}
\]

when defined via **multiplication by the inverse**, equals:

\[
5\cdot3^{-1}\equiv5\cdot4\equiv9\pmod{11}.
\]

Here the fraction notation is merely shorthand for multiplying by the modular inverse, **not** floating-point division or integer division prior to taking a remainder.

### 1.5. Modulus Convention

This lesson works with `m≥2`.

- **`m=0`:** congruence modulo `0` is not used under the standard definition here, and `a.mod(0)` in Java is invalid.
- **Negative `m`:** in number theory it can be converted to `|m|`, but the sample API **requires `m≥2`** to avoid ambiguity.
- **`m=1`:** all integers lie in a single congruence class. This structure is the zero ring, which has degenerate conventions for units and inverses. To align with standard modular-inverse problems and programming APIs, the program **rejects `m=1`** and states the necessary-and-sufficient theorem for `m≥2`.

Do not plug `m=1` into Fermat's exponentiation formula or standard solution-counting formulas without a separate specification.

---

## 2. Existence Condition: `gcd(a,m)=1`

### 2.1. Theorem

For integer `m` with `m≥2`, an integer `a` has a modular inverse modulo `m` **if and only if**:

\[
\boxed{\gcd(a,m)=1}.
\]

We call `a` and `m` **coprime** (or *relatively prime*) when their greatest common divisor is `1`. `a` itself **does not need to be prime**; it only needs to share no prime factor with `m`.

### 2.2. Proof of Necessity

Suppose there exists `x` such that:

\[
ax\equiv1\pmod m.
\]

By definition of congruence, there exists an integer `k` such that:

\[
ax-1=km.
\]

Hence:

\[
ax-km=1.
\]

Every common divisor of `a` and `m` divides the left-hand side, so it must divide `1`. Therefore:

\[
\gcd(a,m)=1.
\]

Thus **if an inverse exists, the gcd must be `1`**.

### 2.3. Proof of Sufficiency via Bézout

**Bézout's theorem:** for any two integers `a,m` not both zero, there exist integers `x,y` such that:

\[
ax+my=\gcd(a,m).
\]

If `gcd(a,m)=1`, we have:

\[
ax+my=1.
\]

Taking modulo `m`:

\[
ax\equiv1\pmod m,
\]

so `x` is a modular inverse of `a` modulo `m`.

Thus **if the gcd is `1`, an inverse is guaranteed to exist**.

### 2.4. Uniqueness Modulo `m`

Suppose both `x` and `y` are inverses of `a`:

\[
ax\equiv1\pmod m,\quad ay\equiv1\pmod m.
\]

Subtracting gives:

\[
a(x-y)\equiv0\pmod m.
\]

Because `gcd(a,m)=1`, `a` can be validly canceled from the congruence, yielding:

\[
x-y\equiv0\pmod m.
\]

Therefore:

\[
\boxed{x\equiv y\pmod m}.
\]

The inverse is **unique modulo `m`**, even though infinitely many integer representatives exist. Normalizing into `[0,m)` produces a single unique integer.

### 2.5. Existence Examples

| a | m | gcd(a,m) | Inverse exists? | Canonical representative |
| ---: | ---: | ---: | --- | ---: |
| 3 | 11 | 1 | Yes | 4 |
| 7 | 26 | 1 | Yes | 15 |
| 10 | 17 | 1 | Yes | 12 |
| 14 | 33 | 1 | Yes | 26 |
| −3 | 11 | 1 | Yes | 7 |
| 6 | 9 | 3 | No | — |
| 0 | 7 | 7 | No | — |
| 1 | 2 | 1 | Yes | 1 |

Verification:

\[
7\cdot15=105\equiv1\pmod{26},
\]

\[
10\cdot12=120\equiv1\pmod{17},
\]

\[
14\cdot26=364\equiv1\pmod{33}.
\]

For `a=−3` and `m=11`:

\[
-3\equiv8\pmod{11},
\]

\[
8\cdot7=56\equiv1\pmod{11}.
\]

For `a=6, m=9`:

\[
\gcd(6,9)=3\ne1.
\]

No `x` can satisfy `6x≡1(mod 9)`, because every `6x` is divisible by `3`, whereas `1` is not.

### 2.6. Units Modulo `m`

The congruence classes that have inverses form the **multiplicative group of units modulo `m`**, commonly denoted:

\[
(\mathbb Z/m\mathbb Z)^\times.
\]

For `m=10`, the invertible representatives are:

```text
1, 3, 7, 9
```

because they are coprime with `10`.

The values:

```text
0, 2, 4, 5, 6, 8
```

do not have inverses modulo `10`.

The number of invertible congruence classes equals **Euler's totient function** `φ(m)`. When `m` is a prime `p`, every nonzero class is invertible and `φ(p)=p-1`.

---

## 3. Why You Cannot Blindly Divide or Cancel Factors

In ordinary arithmetic:

\[
ax=ay\quad (a\ne0)
\]

implies `x=y`.

In congruences, however:

\[
ax\equiv ay\pmod m,
\]

to conclude `x≡y(mod m)`, we must have:

\[
\gcd(a,m)=1.
\]

### 3.1. Counterexample Modulo 8

Consider:

\[
2x\equiv2\pmod8.
\]

Both `x=1` and `x=5` satisfy it:

\[
2\cdot1=2\equiv2\pmod8,
\]

\[
2\cdot5=10\equiv2\pmod8.
\]

If we "divide both sides by `2`" to get `x≡1(mod 8)`, we lose the solution `x=5`. In reality:

\[
\gcd(2,8)=2.
\]

We can properly divide the congruence while **reducing the modulus**:

\[
2x\equiv2\pmod8
\iff
x\equiv1\pmod4.
\]

The solutions modulo `8` are `1` and `5`.

### 3.2. Proper Cancellation Rule

If:

\[
ac\equiv bc\pmod m,
\]

let `d=\gcd(c,m)`, then:

\[
\boxed{a\equiv b\pmod{m/d}.}
\]

To preserve the original modulus `m` after canceling `c`, we must have `d=1`. This rule explains why "dividing a congruence" requires checking the greatest common divisor.

### 3.3. When a Problem Writes a Division Expression

An expression like:

\[
a/b\pmod m
\]

can be interpreted as:

\[
a\cdot b^{-1}\pmod m
\]

**only if** `gcd(b,m)=1`. If `gcd` is not `1`, a unique value cannot be assigned via "the inverse of `b`" because the inverse does not exist.

In the non-invertible case, one must separately solve the linear congruence:

\[
bx\equiv a\pmod m,
\]

which may yield **zero solutions** or **multiple solutions**, rather than a single modular division value.

---

## 4. Euclid's Algorithm and Extended Euclid

### 4.1. Euclid's Algorithm for `gcd`

Euclid's algorithm relies on:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

Repeat until the divisor becomes `0`; the remaining nonzero value is the `gcd`.

Example:

```text
gcd(26, 7)

26 = 3*7 + 5
 7 = 1*5 + 2
 5 = 2*2 + 1
 2 = 2*1 + 0

gcd(26,7) = 1
```

Computing `gcd` alone suffices to check whether **the inverse exists**, but does not yield the inverse value itself.

### 4.2. Extended Euclid for Bézout Coefficients

The **extended Euclidean algorithm** (EEA) additionally finds `x,y` such that:

\[
ax+by=\gcd(a,b).
\]

When `b` is the modulus `m` and `gcd` is `1`, `x` is an inverse modulo `m`.

### 4.3. Back-Substitution Example for 7 Modulo 26

From Euclid:

```text
26 = 3*7 + 5
 7 = 1*5 + 2
 5 = 2*2 + 1
```

Back-substitute:

\[
1=5-2\cdot2,
\]

\[
=5-2(7-5)=3\cdot5-2\cdot7,
\]

\[
=3(26-3\cdot7)-2\cdot7,
\]

\[
=\boxed{3\cdot26-11\cdot7}.
\]

Therefore:

\[
7(-11)+26(3)=1.
\]

The coefficient of `7` is `-11`, so:

\[
7^{-1}\equiv-11\equiv15\pmod{26}.
\]

Check:

\[
7\cdot15=105=4\cdot26+1.
\]

### 4.4. Recursive Recurrence of EEA

For nonnegative `a,b` with `b>0`, write:

\[
a=qb+r,\quad q=\lfloor a/b\rfloor,\quad r=a\bmod b.
\]

Suppose the recursive call returns:

\[
bx_1+ry_1=g.
\]

Substitute `r=a-qb`:

\[
bx_1+(a-qb)y_1=g,
\]

\[
ay_1+b(x_1-qy_1)=g.
\]

Hence:

\[
\boxed{x=y_1,\qquad y=x_1-qy_1.}
\]

Base case:

\[
\operatorname{egcd}(a,0)=(a,1,0)
\]

for `a≥0`.

### 4.5. Pseudocode

```text
EXTENDED_GCD(a,b):
    // precondition a>=0, b>=0

    if b==0:
        return (g=a, x=1, y=0)

    q = a div b
    r = a mod b

    (g,x1,y1) = EXTENDED_GCD(b,r)

    x = y1
    y = x1 - q*y1

    return (g,x,y)
```

To compute the inverse:

```text
INVERSE(a,m):
    require m>=2
    a = normalize(a,m)  // 0..m-1

    (g,x,y) = EXTENDED_GCD(a,m)

    if g!=1:
        return NO_INVERSE

    return normalize(x,m)
```

### 4.6. Normalizing Negative Coefficients

Bézout's coefficient `x` can be negative, e.g., `x=−11`. Mathematical normalization formula:

\[
norm(x,m)=((x\bmod m)+m)\bmod m.
\]

In Java `long`, `%` on negative numbers can return a negative value. In Java `BigInteger`, `x.mod(m)` with positive `m` always returns a **nonnegative representative**, so the code can use:

```java
x.mod(modulus)
```

once `modulus` is verified positive.

### 4.7. Complexity

Euclid performs **`O(log m)`** remainder steps when input `a` is already normalized into `0..m−1`. EEA uses the same number of steps with a bit more arithmetic per step.

With fixed-width numbers and `O(1)` arithmetic assumptions, EEA runs in **`O(log m)`** time and `O(log m)` stack if recursive, or `O(1)` auxiliary variables if iterative.

With `BigInteger`, division/multiplication/subtraction on multi-bit numbers **are not constant-time**; `O(log m)` then counts **Euclidean loop iterations**, not exact bit operations. This distinction matters when analyzing algorithms on very large integers.

### 4.8. Why Prefer `BigInteger` for Teaching?

A `long` version of EEA risks overflow when computing intermediate Bézout coefficients for large inputs. Java `BigInteger` keeps integers exact without `long` overflow and offers built-in `gcd`, `mod`, `modPow`, and `modInverse`.

Of course, `BigInteger` still uses RAM and CPU proportional to bit length; it does not make giant-integer arithmetic free.

---

## 5. Computing Inverse via Fermat's Little Theorem

When the modulus is **prime** `p` and `p\nmid a`, Fermat's little theorem states:

\[
a^{p-1}\equiv1\pmod p.
\]

Multiplying both sides by the inverse of `a`, or manipulating within the multiplicative group:

\[
a^{p-2}\equiv a^{-1}\pmod p.
\]

Therefore:

\[
\boxed{a^{-1}\equiv a^{p-2}\pmod p}
\]

**applies only when `p` is prime and `a\not\equiv0\pmod p`.**

### 5.1. Example Modulo 11

Let `a=3, p=11`:

\[
3^{-1}\equiv3^{9}\pmod{11}.
\]

Fast exponentiation gives `4`:

\[
3\cdot4=12\equiv1\pmod{11}.
\]

### 5.2. Binary Exponentiation

To compute `a^e mod m`, do not multiply `a` by itself `e` times. **Binary exponentiation** squares repeatedly and inspects each bit of `e`:

```text
MOD_POW(a,e,m):
    result=1
    base=a mod m

    while e>0:
        if e odd:
            result=result*base mod m

        base=base*base mod m
        e=floor(e/2)

    return result
```

The iteration count is `O(log e)`. With `e=p−2`, this is `O(log p)` iterations, assuming constant-time modular multiplication.

In Java, `BigInteger.modPow(exponent,modulus)` provides efficient modular exponentiation.

### 5.3. Composite Moduli: Fermat Does Not Apply

Example `m=8, a=3`. We have:

\[
\gcd(3,8)=1,
\]

so the inverse exists and equals `3` because:

\[
3\cdot3=9\equiv1\pmod8.
\]

If we **mistakenly** compute `a^{m-2}=3^6` modulo `8`:

\[
3^6\equiv1\pmod8,
\]

we get `1`, yet:

\[
3\cdot1\not\equiv1\pmod8.
\]

Thus never apply `a^{m-2}` to a composite modulus just because `a` and `m` are coprime.

### 5.4. Condition That `a` Is Not Divisible by `p`

Even when `p` is prime:

\[
a\equiv0\pmod p
\]

implies `gcd(a,p)=p\ne1`, so the inverse **does not exist**.

Examples:

```text
0 mod 11   -> no inverse
11 mod 11  -> no inverse
22 mod 11  -> no inverse
```

Never evaluate `0^{p-2}` and treat the result as an inverse.

### 5.5. Case `p=2`

For `p=2`, the only nonzero class is `1`. Fermat uses exponent `p−2=0`:

\[
1^0\equiv1\pmod2.
\]

So `1^{-1}\equiv1(mod 2)`. Code must allow exponent `0` in `modPow`.

### 5.6. Checking Whether `p` Is Prime

If `p` is guaranteed prime by the problem statement, Fermat can be used directly. If `p` is arbitrary input, primality must be checked before applying Fermat.

Java's `BigInteger.isProbablePrime(certainty)` is a **high-confidence probabilistic test**, not an absolute primality proof. The sample code uses it as a **pragmatic input guard**, while emphasizing that Fermat's mathematical requirement remains "truly prime `p`."

If a primality proof is required in an adversarial setting, use a deterministic primality test or certificate suitable for the input domain.

---

## 6. Euler's Theorem: Extending to Composite Moduli

Euler's theorem states: if `gcd(a,m)=1`, then:

\[
\boxed{a^{\varphi(m)}\equiv1\pmod m},
\]

where `\varphi(m)` is the number of residue classes in `1..m−1` coprime with `m`.

Consequently:

\[
\boxed{a^{-1}\equiv a^{\varphi(m)-1}\pmod m}.
\]

### 6.1. Example Modulo 8

`m=8`; the invertible elements are `1,3,5,7`, so `\varphi(8)=4`.

For `a=3`:

\[
3^{-1}\equiv3^{3}\equiv27\equiv3\pmod8.
\]

Check `3·3≡1(mod 8)`.

### 6.2. Why Not Always Use Euler Instead of Euclid?

For a prime modulus `p`, `\varphi(p)=p-1` is immediately known, making Fermat very convenient. For a general composite modulus, computing `\varphi(m)` typically requires **factoring `m`**, which can be harder than finding the inverse via Euclid.

Therefore, if you only need **an arbitrary single inverse**, EEA is the general method: it requires neither `m` to be prime nor factoring `m`.

### 6.3. Do Not Skip `gcd`

Euler also requires `gcd(a,m)=1`. For `a=6, m=9`, `\varphi(9)=6`, yet:

\[
6^6\not\equiv1\pmod9.
\]

You cannot use Euler to compute an inverse that does not exist.

### 6.4. Comparing the Three Methods

| Method | Condition | Special info needed? | Basic step count |
| --- | --- | --- | --- |
| Extended Euclid | `m≥2` and `gcd(a,m)=1` | Does not require `m` prime | `O(log m)` remainder divisions |
| Fermat's Little Theorem | `p` prime, `a\bmod p\ne0` | Know/prove `p` is prime | `O(log p)` exponentiation steps |
| Euler's Theorem | `gcd(a,m)=1` | Know `\varphi(m)` | `O(log \varphi(m))` exponentiation steps, excluding phi |

If exactness is required and `m` is not known to be prime, **Extended Euclid** is the reliable default.

---

## 7. Linear Congruence `ax ≡ b (mod m)`

This is an important application illustrating why **having no inverse** does not mean **every congruence with coefficient `a` has no solution**.

Problem:

\[
ax\equiv b\pmod m,\quad m\ge2.
\]

Let:

\[
d=\gcd(a,m).
\]

### 7.1. Solvability Condition

The congruence has solutions **if and only if**:

\[
\boxed{d\mid b}.
\]

**Necessity:** if `ax≡b(mod m)`, there exists `k` such that `ax-b=km`, i.e.:

\[
ax-km=b.
\]

Because `d` divides both `a` and `m`, `d` must divide `b`.

**Sufficiency:** if `d` divides `b`, divide `a,b,m` by `d`:

\[
a'=a/d,\quad b'=b/d,\quad m'=m/d.
\]

Since:

\[
\gcd(a',m')=1,
\]

the inverse of `a'` modulo `m'` exists (when `m'≥2`). The equation reduces to:

\[
a'x\equiv b'\pmod{m'},
\]

so:

\[
\boxed{x\equiv b'(a')^{-1}\pmod{m'}}.
\]

Hence a solution can always be constructed.

### 7.2. Number of Solutions Modulo `m`

If `d` divides `b` and `m'=m/d\ge2`, there are exactly **`d` distinct solutions modulo `m`**:

\[
\boxed{x=x_0+k\,m',\quad k=0,1,\ldots,d-1},
\]

where:

\[
x_0=(b'\cdot(a')^{-1})\bmod m'.
\]

Because `0≤x_0<m'`, the numbers `x_0+k m'` already lie in `0..m-1` and are all distinct.

If `d=1`, there is **a unique solution modulo `m`**, reducing directly to multiplication by the inverse of `a`.

### 7.3. Special Case `d=m`

If `a≡0(mod m)`, then:

\[
ax\equiv0\pmod m
\]

for **all `x`**. Therefore:

- If `b≡0(mod m)`, **all `m` residue classes** are solutions.
- If `b\not\equiv0(mod m)`, **there is no solution**.

When `d=m`, the reduced modulus is `m'=1`, so **never call `inverse` with modulus `1`**. The Java program handles this branch separately to return all solutions.

### 7.4. Example with Two Solutions

Solve:

\[
6x\equiv8\pmod{14}.
\]

`d=gcd(6,14)=2`, and `2` divides `8`, so solutions exist.

Divide by `2`:

\[
3x\equiv4\pmod7.
\]

Because `3^{-1}\equiv5(mod 7)`:

\[
x\equiv4\cdot5=20\equiv6\pmod7.
\]

There are `d=2` solutions modulo `14`:

\[
x_0=6,\quad x_1=6+7=13.
\]

Check:

\[
6\cdot6=36\equiv8\pmod{14},
\]

\[
6\cdot13=78\equiv8\pmod{14}.
\]

Result:

\[
\boxed{x\in\{6,13\}\pmod{14}}.
\]

### 7.5. Example with No Solution

Solve:

\[
6x\equiv5\pmod{14}.
\]

`gcd(6,14)=2` does not divide `5`, so:

\[
\boxed{\text{No solution}}.
\]

Do not try to find `6^{-1} mod 14` because that inverse does not exist.

### 7.6. Example with Three Solutions

Solve:

\[
12x\equiv9\pmod{21}.
\]

`d=gcd(12,21)=3` and `3|9`. Divide by `3`:

\[
4x\equiv3\pmod7.
\]

`4^{-1}\equiv2(mod 7)`, so:

\[
x\equiv6\pmod7.
\]

There are three solutions modulo `21`:

\[
\boxed{x=6,13,20}.
\]

### 7.7. Example with Coefficient 0

`0x≡0(mod 7)` has all seven solutions `0,1,2,3,4,5,6`.

`0x≡1(mod 7)` has no solution.

The `gcd` criterion still holds:

\[
\gcd(0,7)=7.
\]

- `7|0` → 7 solutions.
- `7\nmid1` → no solution.

---

## 8. Multiple Solutions Do Not Mean a Multi-Valued Inverse

Some people reason:

> Since `6x≡8(mod 14)` has two solutions, `6` has "two inverses modulo `14`."

That is **false**. An inverse of `6` must satisfy:

\[
6x\equiv1\pmod{14},
\]

but:

\[
\gcd(6,14)=2\nmid1,
\]

so **no inverse exists**.

`6x≡8(mod 14)` has two solutions because the right-hand side `8` is **divisible by `gcd`**, not because `6` is invertible. This distinction is vital in API design: provide **`inverse`** returning an `Optional` and **`solveLinearCongruence`** returning a solution family.

### 8.1. Relation to "Dividing Both Sides"

For `ax≡b(mod m)`, only when `gcd(a,m)=1` can we write:

\[
x\equiv b a^{-1}\pmod m
\]

while keeping the same modulus `m`.

When `gcd=d>1` and `d` divides `b`, proper "division" transitions to:

\[
(a/d)x\equiv(b/d)\pmod{m/d}.
\]

Then we must **lift** the solution from modulo `m/d` back to `d` residue classes modulo `m`.

### 8.2. A Verification Invariant

For any valid solution `x`:

\[
(ax-b)\bmod m=0.
\]

When constructing a solution family `x_0+k(m/d)` for `k=0..d-1`, every solution must:

- Lie in `0..m-1`.
- Be distinct.
- Satisfy the congruence.
- Total exactly `d` elements.

These properties are trivial to check by brute force on small moduli.

---

## 9. Java 17+: General Implementation with `BigInteger`

The program below:

- Uses `BigInteger` to avoid overflow when computing Bézout coefficients.
- Uses EEA to find inverses for **any modulus `m≥2`**, without requiring `m` to be prime.
- Normalizes negative `a` or `a` larger than `m` via `a.mod(m)`.
- Returns `Optional.empty()` when `gcd` is not `1`.
- Includes a Fermat example for a known prime modulus, guarded by a probable-prime check as a practical safeguard.
- Solves `ax≡b(mod m)` and represents the **solution family** using `first`, `step`, and `count`, without eagerly allocating a huge list.
- Enumerates solutions only when the count does not exceed a caller-specified limit.
- Enforces `m≥2` as an explicit API contract.
- Prints all hand-worked examples.

File: **`ModularInverseDemo.java`**.

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class ModularInverseDemo {

    private static final BigInteger ZERO =
            BigInteger.ZERO;
    private static final BigInteger ONE =
            BigInteger.ONE;
    private static final BigInteger TWO =
            BigInteger.TWO;

    public record Bezout(
            BigInteger gcd,
            BigInteger x,
            BigInteger y) {
    }

    public record SolutionFamily(
            BigInteger first,
            BigInteger step,
            BigInteger count,
            BigInteger modulus) {

        // All canonical residues, but only for small count.
        public List<BigInteger> listAtMost(int maximum) {
            if (maximum < 0
                    || count.compareTo(
                            BigInteger.valueOf(maximum)) > 0) {
                throw new IllegalArgumentException(
                        "Too many solutions to list");
            }

            List<BigInteger> answer = new ArrayList<>();

            for (BigInteger k = ZERO;
                    k.compareTo(count) < 0;
                    k = k.add(ONE)) {
                answer.add(first.add(k.multiply(step)));
            }

            return answer;
        }
    }

    private static void requireModulus(BigInteger modulus) {
        Objects.requireNonNull(modulus, "modulus");

        if (modulus.compareTo(TWO) < 0) {
            throw new IllegalArgumentException(
                    "modulus must be >= 2");
        }
    }

    // Preconditions: a >= 0 and b >= 0.
    // Returns a*x + b*y == gcd(a,b).
    private static Bezout extendedGcd(
            BigInteger a, BigInteger b) {

        if (b.equals(ZERO)) {
            return new Bezout(a, ONE, ZERO);
        }

        BigInteger[] divRem = a.divideAndRemainder(b);
        BigInteger quotient = divRem[0];
        BigInteger remainder = divRem[1];

        Bezout sub = extendedGcd(b, remainder);

        return new Bezout(
                sub.gcd(),
                sub.y(),
                sub.x().subtract(
                        quotient.multiply(sub.y())));
    }

    public static Optional<BigInteger> inverse(
            BigInteger a, BigInteger modulus) {

        Objects.requireNonNull(a, "a");
        requireModulus(modulus);

        BigInteger normalized = a.mod(modulus);
        Bezout result = extendedGcd(
                normalized, modulus);

        if (!result.gcd().equals(ONE)) {
            return Optional.empty();
        }

        return Optional.of(
                result.x().mod(modulus));
    }

    // Use this only if the modulus is genuinely prime.
    // isProbablePrime(100) screens composites with
    // high confidence, but is not a primality proof.
    public static Optional<BigInteger> inverseFermat(
            BigInteger a, BigInteger prime) {

        Objects.requireNonNull(a, "a");
        requireModulus(prime);

        if (!prime.isProbablePrime(100)) {
            throw new IllegalArgumentException(
                    "modulus is not probably prime");
        }

        BigInteger normalized = a.mod(prime);

        if (normalized.equals(ZERO)) {
            return Optional.empty();
        }

        return Optional.of(
                normalized.modPow(
                        prime.subtract(TWO), prime));
    }

    // Solve a*x == b (mod m), with m >= 2.
    // A family has x = first + k*step,
    // for k = 0 .. count-1, all modulo m.
    public static Optional<SolutionFamily> solveLinear(
            BigInteger a,
            BigInteger b,
            BigInteger modulus) {

        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        requireModulus(modulus);

        BigInteger d = a.gcd(modulus);

        if (!b.mod(d).equals(ZERO)) {
            return Optional.empty();
        }

        // a is divisible by m, so ax == 0 (mod m).
        // If d | b, then b is also 0 modulo m:
        // every residue is a solution.
        if (d.equals(modulus)) {
            return Optional.of(
                    new SolutionFamily(
                            ZERO, ONE, modulus, modulus));
        }

        BigInteger reducedModulus =
                modulus.divide(d);
        BigInteger reducedA = a.divide(d);
        BigInteger reducedB = b.divide(d);

        BigInteger reducedInverse = inverse(
                reducedA, reducedModulus).orElseThrow();

        BigInteger first = reducedInverse
                .multiply(reducedB)
                .mod(reducedModulus);

        return Optional.of(
                new SolutionFamily(
                        first,
                        reducedModulus,
                        d,
                        modulus));
    }

    private static BigInteger bi(long value) {
        return BigInteger.valueOf(value);
    }

    private static String showInverse(
            Optional<BigInteger> result) {
        return result.map(BigInteger::toString)
                .orElse("none");
    }

    private static String showSolutions(
            Optional<SolutionFamily> result) {
        return result.map(
                family -> family.listAtMost(100).toString())
                .orElse("none");
    }

    public static void main(String[] args) {
        System.out.println(
                "inverse(3 mod 11): "
                + showInverse(inverse(bi(3), bi(11))));

        System.out.println(
                "inverse(7 mod 26): "
                + showInverse(inverse(bi(7), bi(26))));

        System.out.println(
                "inverse(10 mod 17): "
                + showInverse(inverse(bi(10), bi(17))));

        System.out.println(
                "inverse(6 mod 9): "
                + showInverse(inverse(bi(6), bi(9))));

        System.out.println(
                "inverse(-3 mod 11): "
                + showInverse(inverse(bi(-3), bi(11))));

        System.out.println(
                "inverse(0 mod 7): "
                + showInverse(inverse(bi(0), bi(7))));

        System.out.println(
                "verify 7*15 mod 26: "
                + bi(7).multiply(bi(15)).mod(bi(26)));

        Bezout bz = extendedGcd(bi(7), bi(26));
        System.out.println(
                "Bezout(7,26): gcd=" + bz.gcd()
                + ", x=" + bz.x()
                + ", y=" + bz.y());

        System.out.println(
                "Fermat inverse(3 mod 11): "
                + showInverse(inverseFermat(
                        bi(3), bi(11))));

        System.out.println(
                "Fermat inverse(0 mod 11): "
                + showInverse(inverseFermat(
                        bi(0), bi(11))));

        System.out.println(
                "6x = 8 (mod 14): "
                + showSolutions(solveLinear(
                        bi(6), bi(8), bi(14))));

        System.out.println(
                "6x = 5 (mod 14): "
                + showSolutions(solveLinear(
                        bi(6), bi(5), bi(14))));

        System.out.println(
                "0x = 0 (mod 7): "
                + showSolutions(solveLinear(
                        bi(0), bi(0), bi(7))));

        System.out.println(
                "12x = 9 (mod 21): "
                + showSolutions(solveLinear(
                        bi(12), bi(9), bi(21))));

        System.out.println(
                "inverse(42 mod 2017): "
                + showInverse(inverse(bi(42), bi(2017))));

        boolean invalidModulusRejected = false;

        try {
            inverse(bi(3), bi(1));
        } catch (IllegalArgumentException ex) {
            invalidModulusRejected = true;
        }

        System.out.println(
                "m<=1 rejected: "
                + invalidModulusRejected);
    }
}
```

### 9.1. Compile and Run Commands

Use JDK 17 or later:

```bash
javac ModularInverseDemo.java
java ModularInverseDemo
```

**Exact expected stdout:**

```text
inverse(3 mod 11): 4
inverse(7 mod 26): 15
inverse(10 mod 17): 12
inverse(6 mod 9): none
inverse(-3 mod 11): 7
inverse(0 mod 7): none
verify 7*15 mod 26: 1
Bezout(7,26): gcd=1, x=-11, y=3
Fermat inverse(3 mod 11): 4
Fermat inverse(0 mod 11): none
6x = 8 (mod 14): [6, 13]
6x = 5 (mod 14): none
0x = 0 (mod 7): [0, 1, 2, 3, 4, 5, 6]
12x = 9 (mod 21): [6, 13, 20]
inverse(42 mod 2017): 1969
m<=1 rejected: true
```

### 9.2. How `extendedGcd` Works

The helper `extendedGcd(a,b)` takes **two nonnegative integers**. At base case `b=0`, it returns:

```text
gcd=a, x=1, y=0
```

because `a*1+0*0=a`.

At each recursive branch, it receives Bézout coefficients for `(b,a mod b)` and transforms them using quotient `a/b`. It returns:

\[
a\cdot x+b\cdot y=\gcd(a,b).
\]

`inverse` already normalizes `a` into `0..m-1` and requires `m≥2`, so the nonnegative precondition is guaranteed.

### 9.3. Purpose of `Optional`

An inverse **might not exist**. Returning:

```java
Optional<BigInteger>
```

helps callers distinguish a valid result from the nonexistence case. Never return `0` to indicate failure, as `0` can be misunderstood in another API; for `m≥2`, `0` is never an inverse, yet `Optional` still communicates intent clearly.

`inverse(6,9)` returns `Optional.empty()` rather than computing a bogus value.

### 9.4. Why `BigInteger.mod` Instead of `%`

`BigInteger.mod(modulus)` returns a value in `[0,m)` when `m>0`. This directly handles negative `a` and negative Bézout coefficients.

Example:

```text
a = -3
m = 11

normalize(-3,11) = 8
inverse(8,11)    = 7
```

Since `8*7=56≡1(mod 11)`, the result is `7`.

### 9.5. `inverseFermat` Does Not Replace Condition Verification

`inverseFermat` checks that `p>1`, runs `isProbablePrime(100)` to **filter out composites with high confidence**, then normalizes `a` and returns empty if `a≡0(mod p)`.

Remember: `isProbablePrime` is a **probabilistic** test; Fermat's theorem mathematically requires `p` to be genuinely prime. In the sample program, `p=11` is a small prime easily verified independently.

### 9.6. What Is `SolutionFamily`?

When a congruence is solvable, `SolutionFamily` stores:

- `first`: smallest solution modulo `m/d`, lying in `0..m/d-1`.
- `step`: `m/d`, spacing between canonical solutions.
- `count`: `d=gcd(a,m)`, number of solutions modulo `m`.
- `modulus`: original modulus `m`.

The solutions are:

\[
first+k\cdot step,\quad k=0,\ldots,count-1.
\]

Instead of eagerly allocating a list of length `count`, the object keeps a **compact** representation. `listAtMost(maximum)` materializes a list only if `count≤maximum`. If `count` is too large, it deliberately throws rather than attempting to allocate unbounded RAM.

### 9.7. Why Not Call `inverse` in the `a≡0` Branch?

If `a` is divisible by `m`, then `d=m`. Dividing `a,b,m` by `d` produces the new modulus `m/d=1`, which violates `inverse`'s contract.

Hence `solveLinear` handles it directly:

- If `b` is divisible by `m`: all `m` residues.
- Otherwise: no solution.

The `b.mod(d)==0` check has already ruled out the no-solution case before entering this branch.

### 9.8. Arithmetic Safety

Operations like:

```text
a*x + m*y
inverse * reducedB
first + k*step
```

can exceed `long` range on large inputs. `BigInteger` prevents integer overflow, though memory and CPU time still scale with operand size.

When solution count `d` is huge, never materialize all `d` elements. The sample uses `maximum` as a resource-control guard when listing solutions.

---

## 10. Complexity and Data Type Choices

### 10.1. Single Inverse Query via EEA

With `a` normalized into `0..m−1`:

- Euclid/EEA runs in `O(log m)` remainder steps.
- Recursive stack space is `O(log m)` frames; iterative space is `O(1)` arithmetic variables assuming fixed-size integers.

If `m` fits in `long` and intermediate coefficients are kept safe, a fixed-width integer implementation is typically very fast.

With `BigInteger`, dividing multi-bit numbers is not `O(1)`. Therefore the **`O(log m)`** bound describes **the number of Euclidean steps**, not full bit complexity.

### 10.2. Fermat via `modPow`

For prime `p`:

\[
a^{-1}\equiv a^{p-2}\pmod p.
\]

Binary exponentiation performs `O(log p)` modular multiplications at the abstract level. With `BigInteger`, the cost of each modular multiplication depends on the bit length of `p`.

### 10.3. Solving Linear Congruences

Computing `gcd` and inverse on the reduced modulus takes `O(log m)` Euclidean steps, plus `BigInteger` bit cost. Representing the solution as a `SolutionFamily` takes `O(1)` object structure.

If **enumerating** all `d` solutions, you need `O(d)` output elements and at least `O(d)` generation time. Never claim that solving and printing all `d` solutions still takes `O(log m)`.

### 10.4. When to Choose `int`, `long`, or `BigInteger`?

- `int` fits small moduli, though `a*b` overflows easily.
- `long` widens the range, yet `a*b` still overflows when `a,b` are around `10^{18}`.
- `BigInteger` avoids overflow exactly at higher CPU/RAM cost; ideal for general, easily proven code.
- If a problem guarantees `m≤10^9+7`, `long` can hold products of two residues around `10^9` (since the product is below `10^{18}`), provided bounds are verified.
- If `m` and operands can approach `Long.MAX_VALUE`, use overflow-safe modular multiplication or `BigInteger`.

### 10.5. Negative Numbers in Java

For primitive types:

```java
-3 % 11
```

evaluates to **`−3`**, not `8`.

The mathematical normalization:

```java
long r = ((a % m) + m) % m;
```

requires care in `(a % m)+m` if `m` is very close to the `long` limit. With `m≥2` and `BigInteger`, directly use:

```java
a.mod(m)
```

to obtain a nonnegative representative without overflow.

---

## 11. Computing Many Inverses Modulo a Prime

Suppose prime `p` is known, and we need `inv[1],inv[2],...,inv[N]` with:

\[
1\le N<p.
\]

There is a very useful preprocessing recurrence:

\[
inv[1]=1.
\]

For `2≤i≤N`:

\[
\boxed{
inv[i]\equiv
-\left\lfloor\frac p i\right\rfloor
\cdot inv[p\bmod i]
\pmod p.
}
\]

Canonical representative:

\[
inv[i]=
\left(p-\left(\left\lfloor p/i\right\rfloor
\cdot inv[p\bmod i]\right)\bmod p\right)\bmod p.
\]

### 11.1. Proof of the Formula

Write:

\[
p=q i+r,\quad 0\le r<i.
\]

Taking modulo `p`:

\[
r\equiv-qi\pmod p.
\]

With prime `p` and `1≤i<p`, both `i` and `r` (when `r>0`) are nonzero modulo `p` and invertible. Multiplying by the inverses of `r` and `i` yields:

\[
i^{-1}\equiv-q\,r^{-1}\pmod p.
\]

This is the formula above with `r=p\bmod i`.

When `p` is prime and `i<p`, `r=0` happens only if `i` divides `p`, i.e., `i=p`, which is excluded by `N<p`.

### 11.2. Example `p=11`

`inv[1]=1`.

For `i=2`:

\[
q=11/2=5,\quad r=1,
\]

\[
inv[2]\equiv-5\,inv[1]\equiv6\pmod{11}.
\]

For `i=3`:

\[
q=3,\quad r=2,
\]

\[
inv[3]\equiv-3\cdot6=-18\equiv4\pmod{11}.
\]

Check:

\[
2\cdot6=12\equiv1\pmod{11},
\]

\[
3\cdot4=12\equiv1\pmod{11}.
\]

### 11.3. Cost

For prime `p` and `N<p`, the table takes **`O(N)`** time and `O(N)` space assuming `O(1)` modular multiplication.

For `p≈10^9+7` using Java `long`, the product `(p/i)\cdot inv[p\bmod i]` stays below `p^2≈10^{18}`, though bounds must be checked if `p` or `N` is larger.

### 11.4. Do Not Blindly Apply the Table Formula to Composite Moduli

For composite moduli, `r=p\bmod i` may be **non-invertible**, even when `i` is invertible; the derivation above fails compared to the prime case.

If many inverses modulo a composite are needed, check `gcd` individually or exploit specific arithmetic structure; never apply the prime-table recurrence without verifying hypotheses.

---

## 12. Modular Inverse in Combinatorics

A classic application is computing:

\[
\binom nk \bmod p
\]

for prime `p`.

If `0≤k≤n<p`, the factorials `n!, k!, (n-k)!` are all **nonzero modulo `p`**, hence invertible.

Then:

\[
\boxed{
\binom nk\equiv
fact[n]\cdot
invFact[k]\cdot
invFact[n-k]\pmod p.
}
\]

You can precompute:

```text
fact[0]=1
fact[i]=fact[i-1]*i mod p

invFact[n]=fact[n]^(p-2) mod p

for i from n down to 1:
    invFact[i-1]=invFact[i]*i mod p
```

### 12.1. Why Must `n<p` in This Basic Method?

If `n≥p`, `n!` contains the factor `p`, so:

\[
n!\equiv0\pmod p.
\]

Zero **has no inverse modulo `p`**. Thus you cannot directly use `invFact[n]` in that case.

When `n` can reach or exceed `p`, use another technique such as **Lucas's theorem**, counting the exponent of `p` in factorials, or specialized prime-modulus combinatorial algorithms.

### 12.2. What About Composite Moduli?

If `m` is composite, even when `n<m`, some factorial factors may not be coprime to `m`. Then the factorial can be **non-invertible**.

For example, modulo `8`, `2!=2` and:

\[
\gcd(2,8)=2.
\]

`(2!)^{-1} mod 8` does not exist. "Dividing factorials modulo 8" using ordinary modular inverses is wrong.

To compute binomial coefficients modulo a composite, use techniques adapted to the prime factorization of `m` instead of applying the prime formula.

### 12.3. Avoid Dividing Before Taking Modulo

The expression:

\[
\frac{n!}{k!(n-k)!}
\]

is an ordinary integer, yet computing factorials modulo `m` **before dividing** can make the denominator non-invertible. These two operations **do not commute arbitrarily**.

Specifically:

```text
integer division, then mod
```

cannot be replaced by:

```text
mod both sides, then integer division
```

without a specific number-theoretic justification.

---

## 13. Chinese Remainder Theorem and the Role of the Inverse

Consider the system:

\[
x\equiv a\pmod{m_1},
\]

\[
x\equiv b\pmod{m_2}.
\]

When `gcd(m_1,m_2)=1`, the Chinese Remainder Theorem (**CRT**) guarantees a unique solution class modulo `m_1m_2`.

One construction:

\[
x=a+m_1t.
\]

Substitute into the second congruence:

\[
m_1t\equiv b-a\pmod{m_2}.
\]

Because `gcd(m_1,m_2)=1`, the inverse `m_1^{-1} mod m_2` exists, giving:

\[
t\equiv(b-a)\,m_1^{-1}\pmod{m_2}.
\]

### 13.1. Example

```text
x ≡ 2 (mod 3)
x ≡ 3 (mod 5)
```

Set `x=2+3t`. Then:

\[
3t\equiv1\pmod5.
\]

The inverse of `3` modulo `5` is `2`, so:

\[
t\equiv2\pmod5.
\]

Therefore:

\[
x\equiv2+3\cdot2=8\pmod{15}.
\]

Check:

\[
8\bmod3=2,\quad8\bmod5=3.
\]

### 13.2. When Two Moduli Are Not Coprime

If `gcd(m_1,m_2)>1`, the inverse `m_1^{-1} mod m_2` does not exist. Yet a general CRT system **can still have a solution** if the two residues are compatible modulo their `gcd`.

Never conclude "no inverse ⇒ every CRT system has no solution." Solve the congruence system with its own compatibility condition.

---

## 14. Additional Mathematical Remarks

### 14.1. Inverse of a Product

If `gcd(a,m)=gcd(b,m)=1`, both `a` and `b` are invertible, and:

\[
(ab)^{-1}\equiv a^{-1}b^{-1}\pmod m.
\]

Proof:

\[
(ab)(a^{-1}b^{-1})
=(aa^{-1})(bb^{-1})\equiv1\pmod m.
\]

If either factor is non-invertible, the product is also non-invertible in the ring `\mathbb Z/m\mathbb Z`.

### 14.2. Inverse of an Inverse

If `x=a^{-1} mod m`, then:

\[
x^{-1}\equiv a\pmod m.
\]

Because `ax≡1` is symmetric. This yields a useful test property:

```text
inverse(inverse(a,m),m) == normalize(a,m)
```

whenever `gcd(a,m)=1`.

### 14.3. Inverse of the Additive Opposite

If `a` is invertible:

\[
(-a)^{-1}\equiv-a^{-1}\pmod m.
\]

For example, `a=3, m=11`: the inverse of `a` is `4`; the inverse of `−3` is `−4≡7` modulo `11`.

### 14.4. Inverse of a Power

If `a` is invertible, then:

\[
(a^k)^{-1}\equiv(a^{-1})^k\pmod m
\]

for nonnegative integer `k`. You do not need to materialize a huge integer `a^k`; use modular exponentiation.

### 14.5. Negative Exponents

In the group of units modulo `m`, we can define:

\[
a^{-k}\equiv(a^{-1})^k\pmod m,\quad k>0.
\]

If `gcd(a,m)>1`, however, `a^{-1}` does not exist, so negative-exponent notation is invalid in modular multiplication.

### 14.6. Counting Invertible Elements

From `0` to `m−1`, there are exactly `φ(m)` integers coprime to `m` that have inverses. For prime `p`, there are `p−1` invertible elements; for `m=12`, only `1,5,7,11` are invertible, so `φ(12)=4`.

### 14.7. Never Approximate an Inverse via Floating-Point Division

Taking `1.0/a` in floating point and rounding has no meaning for solving `ax≡1(mod m)`. A modular inverse lives in **integer congruence classes** and must be checked and computed with exact integer arithmetic.

---

## 15. Common Implementation Pitfalls

1. **Skipping `gcd(a,m)=1`**, returning an "inverse" for a non-invertible `a`.
2. **Using `a^{m-2}` for a composite modulus**, misapplying Fermat.
3. **Using Fermat when `a` is divisible by `p`**, even though `0` has no inverse.
4. **Checking only `a≠0`**, forgetting that nonzero `a` can still lack an inverse modulo a composite.
5. **Assuming every `ax≡b` has a unique solution**, ignoring `gcd(a,m)\mid b`.
6. **Concluding all `ax≡b` are unsolvable when `gcd>1`**, missing multi-solution cases.
7. **Dividing `a,b` by `d` while forgetting to divide `m` by `d`**, producing the wrong solution set.
8. **Returning only the solution modulo `m/d`**, missing the `d` lifted solutions modulo `m`.
9. **Not handling `d=m`**, attempting to call `inverse` with reduced modulus `1`.
10. **Not normalizing negative `a`**, returning negative values or causing modulo errors.
11. **Not normalizing negative Bézout coefficient**, e.g., `−11` instead of `15` when a canonical representative is expected.
12. **Confusing the Bézout coefficient of `m` with that of `a`**, returning the wrong inverse.
13. **Swapping `a,m` in EEA without swapping coefficients**, mixing up `x,y`.
14. **Using `int` to multiply two large residues**, overflowing before `%`.
15. **Using `long` when the modulus is near `2^63`**, risking overflow in coefficient arithmetic.
16. **Assuming `BigInteger` arithmetic is `O(1)`**, ignoring bit cost.
17. **Not rejecting `m≤1` per API contract**, creating inconsistent edge cases.
18. **Calling `BigInteger.mod` with non-positive modulus**, throwing `ArithmeticException`.
19. **Using primitive Java `a % m` and assuming it is nonnegative**, failing on negative `a`.
20. **Treating `BigInteger.isProbablePrime` as a certainty proof**, misjudging confidence guarantees.
21. **Reducing `n!` modulo `p` and inverting when `n≥p`**, when in fact `n!≡0`.
22. **Applying the prime-modulus `inv[i]` recurrence to composite moduli**, lacking the required condition.
23. **Listing all solutions when `d` is huge**, exhausting RAM.
24. **Not verifying results via `a*x mod m==1`**, missing easily caught logic bugs.
25. **Not checking `ax≡b` solutions by brute force on small `m`**, missing lifting bugs.
26. **Confusing infinitely many integer representatives with the number of solutions modulo `m`**, failing to specify the canonical range.
27. **Conflating "no inverse exists" with "the linear congruence always has no solution"**.
28. **Using integer division to emulate modular fractions**, failing whenever the denominator is invertible modulo `m` yet integer division truncates.
29. **Forgetting exponent `0` in Fermat for `p=2`**, mishandling a valid case.
30. **Forgetting that the inverse is unique per congruence class**, where two implementations might yield different raw Bézout `x` values that match once normalized.

---

## 16. Independent Testing and Invariants

### 16.1. Brute-Force Inverse Oracle

For small modulus `m`, test every `x` in `0..m-1`:

```text
BRUTE_INVERSE(a,m):
    require m>=2
    answers = []

    for x = 0..m-1:
        if normalize(a*x,m) == 1:
            answers.add(x)

    return answers
```

If `gcd(a,m)=1`, the list must contain **exactly one element**, matching the normalized EEA result.

If `gcd(a,m)>1`, the list must be **empty**.

### 16.2. Linear Congruence Oracle

For small `a,b,m`:

```text
BRUTE_SOLVE(a,b,m):
    answers = []

    for x = 0..m-1:
        if normalize(a*x-b,m) == 0:
            answers.add(x)

    return answers
```

Compare this list against:

\[
\{x_0+k(m/d)\mid k=0,\ldots,d-1\}
\]

when `d` divides `b`, or the empty list when `d` does not divide `b`.

### 16.3. Mandatory Test Cases

| a | m | Inverse |
| ---: | ---: | --- |
| 3 | 11 | 4 |
| 7 | 26 | 15 |
| 10 | 17 | 12 |
| 6 | 9 | None |
| −3 | 11 | 7 |
| 0 | 7 | None |
| 1 | 2 | 1 |
| 14 | 33 | 26 |
| 42 | 2017 | 1969 |

Linear congruence cases `ax≡b`:

| Equation | Canonical solutions |
| --- | --- |
| `6x≡8(mod 14)` | `[6,13]` |
| `6x≡5(mod 14)` | `[]` |
| `0x≡0(mod 7)` | `[0,1,2,3,4,5,6]` |
| `0x≡1(mod 7)` | `[]` |
| `9x≡0(mod 12)` | `[0,4,8]` |
| `12x≡9(mod 21)` | `[6,13,20]` |

### 16.4. Small-Bound Randomized Testing

Generate many triples:

```text
m from 2 to 50
a from -60 to 60
b from -6 to 6
```

For each triple:

1. Compute the inverse using EEA.
2. Compute `gcd` using an independent Euclid implementation.
3. Brute-force `x` in `0..m-1` to test `ax≡1`.
4. Verify inverse existence **iff `gcd=1`**.
5. Solve `ax≡b` via the reduced-modulus formula.
6. Brute-force all `x` to compare solution sets.
7. Test `d=m`, `a=0`, and negative `b`.
8. Check that all solutions lie in `0..m-1` and have no duplicates.

This verification catches negative-sign bugs, off-by-one errors, wrong step sizes, and EEA flaws.

### 16.5. Invariants to Assert

If returning an inverse `x`:

\[
0\le x<m,
\]

\[
(a\cdot x)\bmod m=1,
\]

\[
\gcd(a,m)=1.
\]

If returning a solution family for `ax≡b`:

\[
solutionCount=\gcd(a,m),
\]

\[
stride=m/\gcd(a,m),
\]

and every canonical solution must satisfy:

\[
(a\cdot x-b)\bmod m=0.
\]

If reporting "no solution," verify:

\[
\gcd(a,m)\nmid b.
\]

### 16.6. Testing Fermat Against EEA

For a known prime `p`, test every `a` in `1..p-1`:

```text
inverseEEA(a,p)
==
powMod(a,p-2,p)
```

Then test `a=0, p, 2p` and verify that neither function returns an inverse.

Never use Fermat on a composite modulus as an oracle for EEA: Fermat has no validity there.

---

## 17. Self-Check Exercises

### Exercise 1 — Definition

What equation must the modular inverse of `a` modulo `m` satisfy? Is it unique as an absolute integer or unique modulo `m`?

### Exercise 2 — Existence Condition

State the necessary and sufficient condition for `a` to have an inverse modulo `m≥2`.

### Exercise 3 — Small Example

Find `3^{-1} mod 11` and verify by multiplication.

### Exercise 4 — Nonexistence

Why does `6^{-1} mod 9` not exist?

### Exercise 5 — Negative Input

Find the inverse of `−3` modulo `11`.

### Exercise 6 — Bézout

From `7(-11)+26(3)=1`, find the inverse of `7` modulo `26`.

### Exercise 7 — Extended Euclid

If the recursive call gives `bx_1+(a mod b)y_1=g`, express the coefficients `x,y` of `ax+by=g`.

### Exercise 8 — Uniqueness

Prove that if both `x` and `y` are inverses of `a` modulo `m`, then `x≡y(mod m)`.

### Exercise 9 — Factor Cancellation

What are the solutions to `2x≡2(mod 8)`? Why is `x≡1(mod 8)` incomplete?

### Exercise 10 — Composite Modulus

Does the inverse of `3` modulo `8` exist? If so, what is it?

### Exercise 11 — Fermat Violating Condition

Why shouldn't we use `3^{8-2} mod 8` to find the inverse of `3` modulo `8`?

### Exercise 12 — Fermat Satisfying Condition

Find the inverse of `3` modulo `11` using Fermat's little theorem.

### Exercise 13 — Prime Zero

With `p=11`, why does `11` have no inverse modulo `11` even though `p` is prime?

### Exercise 14 — Euler

With `m=8`, compute `φ(8)` and use Euler's theorem to find the inverse of `3`.

### Exercise 15 — Congruence Equation

State the condition for `ax≡b(mod m)` to have a solution in terms of `d=gcd(a,m)`.

### Exercise 16 — Two Solutions

Solve `6x≡8(mod 14)` and list the canonical solutions.

### Exercise 17 — No Solution

Solve `6x≡5(mod 14)`.

### Exercise 18 — Three Solutions

Solve `12x≡9(mod 21)`.

### Exercise 19 — Zero Coefficient

Solve `0x≡0(mod 7)` and `0x≡1(mod 7)`.

### Exercise 20 — Total Solution Count

If `d` divides `b` and `d=gcd(a,m)`, how many distinct solutions exist modulo `m`?

### Exercise 21 — Lifting Solutions

After reducing `ax≡b(mod m)` to `a'x≡b'(mod m/d)`, how do you obtain all solutions modulo `m`?

### Exercise 22 — Java `BigInteger`

Why is `BigInteger.mod(m)` with `m>0` more convenient than `long`'s `%` operator when `a` is negative?

### Exercise 23 — Overflow

If the modulus is near the `long` limit, why can `(a*b)%m` fail even when `a,b` are both in `0..m-1`?

### Exercise 24 — Many Inverses

State the preprocessing recurrence `inv[i]` modulo a prime `p` and the constraint on `i`.

### Exercise 25 — Combinatorics

Why does the simple factorial-inverse formula for `C(n,k) mod p` require `n<p` when using `invFact[n]`?

### Exercise 26 — CRT

Solve `x≡2(mod 3)` and `x≡3(mod 5)` using modular inverses.

### Exercise 27 — Double Inverse

If `a` is invertible, what does `inverse(inverse(a,m),m)` equal modulo `m`?

### Exercise 28 — Test Oracle

Describe how to verify an inverse algorithm by brute force when `m≤50`.

### Exercise 29 — Distinguishing Problems

Why does "`a` has no inverse" not imply "`ax≡b(mod m)` is necessarily unsolvable"?

### Exercise 30 — Modulus `1`

Why does the sample code intentionally reject `m=1`, and how does that affect the `a≡0(mod m)` branch in the congruence solver?

### Suggested Answers

1. `ax≡1(mod m)`; the inverse is unique **per congruence class modulo `m`**, not unique as an integer.
2. `gcd(a,m)=1`.
3. `4`; because `3*4=12≡1(mod 11)`.
4. `gcd(6,9)=3`, so every `6x` is divisible by `3` and cannot be congruent to `1` modulo `9`.
5. `7` because `(-3)*7=-21≡1(mod 11)`.
6. The coefficient of `7` is `−11`, which normalizes to `−11 mod 26=15`.
7. `x=y_1` and `y=x_1-(a div b)y_1`.
8. From `a(x-y)≡0` and `gcd(a,m)=1`, canceling `a` is valid, giving `x-y≡0`.
9. `x=1,5(mod 8)`; because `gcd(2,8)=2`, it only implies `x≡1(mod 4)`.
10. Yes; `3^{-1}≡3(mod 8)` because `3*3=9≡1`.
11. Modulus `8` is composite and fails Fermat's condition; `3^6 mod 8=1` is not the inverse.
12. `3^9 mod 11=4`.
13. `11≡0(mod 11)`, `gcd(11,11)=11`, so no inverse exists.
14. `φ(8)=4`; `3^{φ(8)-1}=3^3=27≡3(mod 8)`.
15. Solvable **iff `d` divides `b`**.
16. `d=2`, reduces to `3x≡4(mod 7)`, solutions `[6,13]` modulo `14`.
17. No solution because `2` does not divide `5`.
18. `d=3`, solutions `[6,13,20]` modulo `21`.
19. The first has all seven classes `0..6`; the second has no solution.
20. Exactly `d` solutions modulo `m`.
21. If `x0` is the canonical solution modulo `m'=m/d`, take `x0+k*m'` for `k=0..d−1`.
22. `BigInteger.mod` returns a nonnegative representative when `m` is positive, without overflowing or needing sign correction like `long %`.
23. The product `a*b` can exceed `long` limits **before** the remainder is taken.
24. `inv[1]=1`, `inv[i]=-(p div i)*inv[p mod i] mod p`, with `p` prime and `1≤i<p`.
25. When `n≥p`, `n!≡0(mod p)`, so it is not invertible and ordinary `invFact[n]` cannot be computed.
26. `x≡8(mod 15)`.
27. `a mod m`.
28. Iterate `x` from `0` to `m−1`, check `ax≡1`, and compare against `gcd` and the EEA result.
29. `ax≡b` can have `d>1` solutions if `gcd(a,m)=d` divides `b`, even though `ax≡1` has no solution.
30. Because `m=1` is a degenerate ring with special conventions; when `d=m`, the solver must return "all residue classes" **without calling `inverse` on `m/d=1`**.

---

## Key Takeaways

**The inverse of `a` modulo `m` exists if and only if `gcd(a,m)=1`, for `m≥2`**. When it exists, the inverse is unique **modulo `m`**, and can be computed generally via **Extended Euclid** from Bézout's identity:

\[
ax+my=1\implies x\equiv a^{-1}\pmod m.
\]

If the modulus `p` is prime and `a\not\equiv0(mod p)`, **Fermat's little theorem** gives:

\[
a^{-1}\equiv a^{p-2}\pmod p.
\]

Never apply Fermat's formula to composite moduli; never "divide a congruence" when the coefficient is non-invertible.

For `ax≡b(mod m)`, let `d=gcd(a,m)`:

- If `d\nmid b`: **no solution**.
- If `d\mid b`: there are **exactly `d` distinct solutions modulo `m`**. When `m/d≥2`, solve using the inverse of `a/d` modulo `m/d` and lift `x=x0+k(m/d)`; if `d=m` and `b≡0(mod m)`, every residue class is a solution.

When programming in Java, **normalize negative values**, use **`BigInteger`** when needed to prevent overflow, and always verify inverses via `a*x≡1(mod m)` and congruence solutions via `a*x≡b(mod m)`.
