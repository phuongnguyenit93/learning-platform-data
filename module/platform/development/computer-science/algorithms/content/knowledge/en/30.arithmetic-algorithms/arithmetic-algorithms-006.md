# Solving Systems of Congruences with the Chinese Remainder Theorem

The **Chinese Remainder Theorem** (**CRT**) is an arithmetic tool for simultaneously satisfying multiple remainder constraints on **the same integer `x`**. Instead of testing `x` one by one, we use the relationships between moduli, the **greatest common divisor (`gcd`)**, the **modular inverse**, and the **extended Euclidean algorithm** to determine whether a system is consistent, then compute a canonical solution and **the period of all solutions**.

This lesson belongs to **Number-Theoretic Algorithms**. The focus is not only the CRT formula for **pairwise coprime** moduli, but also **generalized CRT**: moduli may share common factors, in which case some systems have **no solution**, while consistent systems form **a single unique congruence class modulo the least common multiple (`lcm`)**.

After this lesson, you should be able to:

1. Translate remainder conditions into a system of congruences and properly normalize negative residues.
2. Distinguish classical CRT for pairwise coprime moduli from **pairwise merging** for general systems.
3. Prove the exact solvability condition: `gcd(m,n)` must divide `b−a` when merging two congruences.
4. Implement it in Java 17+ using **`BigInteger`** to prevent overflow, using Extended Euclid for inverses, returning **no solution** or `x ≡ r (mod M)`, and testing by brute force on small moduli.

**Assumptions and conventions:** Moduli `m_i` are **positive integers**; residues `a_i` may be negative or exceed the modulus and are always normalized into `[0,m_i)`. Modulus `1` is valid; modulus `0` or negative is **rejected by the sample Java API**. The output `x ≡ r (mod M)` means **all integer solutions** are `x=r+kM` for `k∈ℤ`, where `0≤r<M` and `M>0`. Never assume the answer is just a single integer.

## 1. Congruences and Division with Remainder

For a positive modulus `m`, we define:

```text
a ≡ b (mod m)
if and only if m divides (a - b).

Equivalent notation:
m | (a - b)
```

Examples:

```text
17 ≡ 2  (mod 5)     because 17-2=15 is divisible by 5
-1 ≡ 4  (mod 5)     because -1-4=-5 is divisible by 5
23 ≡ 2  (mod 7)     because 23-2=21 is divisible by 7
```

Each condition `x ≡ a (mod m)` is equivalent to:

```text
x = a + k*m
where k is any integer.
```

That is, a single congruence has **infinitely many integer solutions**, all belonging to one congruence class modulo `m`.

### 1.1. Systems of Congruences

A system of `k` congruences has the form:

```text
x ≡ a1 (mod m1)
x ≡ a2 (mod m2)
...
x ≡ ak (mod mk)

with m1, m2, ..., mk > 0.
```

We want to find **an integer `x` satisfying all of them**, or conclude **no such `x` exists**; when solvable, describe **all solutions** as a single canonical congruence class.

Classic example:

```text
x ≡ 2 (mod 3)
x ≡ 3 (mod 5)
x ≡ 2 (mod 7)
```

The smallest nonnegative solution is **23**:

```text
23 mod 3 = 2
23 mod 5 = 3
23 mod 7 = 2
```

All other solutions are `23+105k` for `k∈ℤ`. The number **105** is no accident: it is `lcm(3,5,7)=3×5×7`.

### 1.2. Why Normalize Residues?

A condition written `-1 (mod 5)` and `4 (mod 5)` are **the exact same constraint**. To simplify arithmetic and comparison, use the canonical representative:

```text
aNormalized = a mod m
0 <= aNormalized < m
```

In Java:

```java
BigInteger normalized = a.mod(m); // requires m > 0
```

**Distinguishing `mod` from `remainder`:** For negative inputs, Java's `%` on `int/long` and `BigInteger.remainder` can return a negative remainder. For instance, `-1 % 5 = -1` in Java, whereas `BigInteger.valueOf(-1).mod(BigInteger.valueOf(5)) = 4`.

Never write `a % m` and assume the result always lies in `[0,m)`.

## 2. Classical CRT: Pairwise Coprime Moduli

Two positive integers `m,n` are **coprime** when:

```text
gcd(m,n) = 1
```

A list of moduli is **pairwise coprime** when **every pair of distinct indices** has `gcd` equal to `1`:

```text
gcd(mi,mj) = 1 for all i != j.
```

This is a **stronger** hypothesis than having the `gcd` of the entire list equal `1`. For instance, `gcd(6,10,15)=1`, yet `gcd(6,10)=2`, so `6,10,15` are **not pairwise coprime**.

**Classical CRT:** If moduli `m1,...,mk` are pairwise coprime, the system **always has a solution for every tuple of residues**, and there is **a unique solution class modulo**:

```text
M = m1 * m2 * ... * mk.
```

Here "unique" means a single **canonical representative `r` in `[0,M)`**, not a single integer `x` in `ℤ`.

### 2.1. Direct Construction Formula

Let:

```text
M  = product(mi)
Mi = M / mi
yi = inverse(Mi modulo mi)

x = (sum ai*Mi*yi) modulo M
```

Because the moduli are pairwise coprime:

```text
gcd(Mi, mi) = 1
```

so the inverse `yi` exists satisfying:

```text
Mi * yi ≡ 1 (mod mi).
```

Examining a fixed modulus `mj`:

- Term `j` contributes `aj*Mj*yj ≡ aj (mod mj)`.
- For every `i≠j`, `Mi` contains the factor `mj`, so `ai*Mi*yi ≡ 0 (mod mj)`.

Thus the sum satisfies every single congruence simultaneously.

**Note on modulus 1:** The condition `x≡a (mod 1)` imposes no constraint on `x`. In implementations of the product formula, skip modulus-1 equations or treat their contribution as `0`; do not request a "modular inverse modulo 1," which is not a standard operation. Pairwise merging in later sections handles modulus `1` naturally.

### 2.2. Full Worked Example for `3,5,7`

System:

```text
x ≡ 2 (mod 3)
x ≡ 3 (mod 5)
x ≡ 2 (mod 7)
```

We compute:

```text
M = 3*5*7 = 105

i=1:
    M1 = 105/3 = 35
    35 mod 3 = 2
    inverse(2 modulo 3) = 2
    term1 = 2*35*2 = 140

i=2:
    M2 = 105/5 = 21
    21 mod 5 = 1
    inverse(1 modulo 5) = 1
    term2 = 3*21*1 = 63

i=3:
    M3 = 105/7 = 15
    15 mod 7 = 1
    inverse(1 modulo 7) = 1
    term3 = 2*15*1 = 30

sum = 140 + 63 + 30 = 233

233 mod 105 = 23
```

Conclusion:

```text
x ≡ 23 (mod 105)

Solution set:
x = 23 + 105*k, k in Z.
```

An independent check substitutes `23` back into all three congruences. For canonical solution `23`, each congruence holds.

### 2.3. Why Is the Period the Product of Moduli?

If both `x` and `y` satisfy the system, then:

```text
mi | (x - y) for all i.
```

When the `mi` are **pairwise coprime**, their product `M` also divides `x−y`. Hence `x≡y (mod M)`: all solutions share the same remainder modulo `M`.

Conversely, if `x` is a solution, then `x+kM` is also a solution because `M` is divisible by every `mi`. Therefore all solutions form a single class modulo `M`.

## 3. Generalized CRT: Moduli May Share Factors

When two moduli are not coprime, **not every pair of residues is compatible**.

Consider two congruences:

```text
x ≡ a (mod m)
x ≡ b (mod n)

m > 0, n > 0.
```

**Generalized Pairwise Merging Theorem:**

Let `g=gcd(m,n)`. The system has a solution **if and only if**:

```text
g | (b - a)
```

or equivalently:

```text
a ≡ b (mod g).
```

If solvable, the solution set is **a unique congruence class modulo**:

```text
L = lcm(m,n) = m*(n/g).
```

If the divisibility condition fails, the system has **no solution**.

### 3.1. Compatible Example Even with Shared Factors

```text
x ≡ 2 (mod 6)
x ≡ 8 (mod 14)
```

We have `gcd(6,14)=2` and `8−2=6` is divisible by `2`, so a solution exists.

Canonical solution:

```text
x ≡ 8 (mod 42)
```

Verification:

```text
8 mod 6  = 2
8 mod 14 = 8

lcm(6,14)=42.
```

The solutions are `8,50,92,134,...` and `8−42=−34,...` This is **a class modulo 42**, not modulo `84=6×14`.

### 3.2. Incompatible Example

```text
x ≡ 1 (mod 6)
x ≡ 2 (mod 14)
```

Because `g=2` and `b−a=1` is not divisible by `2`, no `x` can satisfy both simultaneously.

You can see this via parity:

- `x≡1(mod 6)` forces `x` to be **odd**.
- `x≡2(mod 14)` forces `x` to be **even**.

Contradiction, so the system is inconsistent.

**Never use the product-based CRT formula and try to force a modular inverse in this case.** A nonexistent inverse signals an invalid assumption; the key step is to **check compatibility first**.

## 4. Deriving the Pairwise Merging Formula Step by Step

This is the most important algorithm in the lesson, handling both pairwise coprime moduli and moduli sharing common factors.

Suppose we have:

```text
x ≡ a (mod m)
x ≡ b (mod n)
```

Step 1. From the first congruence:

```text
x = a + m*t, with t in Z.
```

Step 2. Substitute into the second congruence:

```text
a + m*t ≡ b (mod n)

m*t ≡ b-a (mod n).
```

Let:

```text
delta = b-a
g = gcd(m,n).
```

Step 3. The condition for `t` to exist is `g|delta`. If `delta mod g != 0`, return **INCONSISTENT**.

Step 4. If divisible, set:

```text
m' = m/g
n' = n/g
d' = delta/g
```

We obtain:

```text
m' * t ≡ d' (mod n').
```

Because `gcd(m',n')=1`, `m'` has an inverse modulo `n'` whenever `n'>1`.

Step 5. Find the inverse `inv` of `m'` modulo `n'`:

```text
m' * inv ≡ 1 (mod n').

t ≡ d' * inv (mod n').
```

Pick canonical representative `t0` in `[0,n')`.

Step 6. Compute:

```text
L = lcm(m,n) = m*n'

r = (a + m*t0) mod L
```

Result:

```text
x ≡ r (mod L), 0 <= r < L.
```

**Special case `n'=1`:** The reduced congruence modulo `1` always holds, requiring no inverse. Pick `t0=0`, then normalize `r=a mod L`. This naturally handles the case where the new modulus `n` already divides `m` and is compatible.

### 4.1. Hand Trace for Moduli 6 and 14

```text
a=2, m=6
b=8, n=14

g=gcd(6,14)=2
delta=8-2=6
6 is divisible by 2 => compatible.

m'=6/2=3
n'=14/2=7
d'=6/2=3

3*t ≡ 3 (mod 7)

inverse(3 modulo 7)=5, because 3*5=15≡1 mod 7.

t ≡ 3*5 ≡ 15 ≡ 1 (mod 7)

L = 6*7=42

r = 2 + 6*1 = 8

Result:
x ≡ 8 (mod 42).
```

### 4.2. Hand Trace with Negative Residue

```text
x ≡ -1 (mod 5)
x ≡  2 (mod 3)
```

Normalize:

```text
-1 (mod 5) = 4 (mod 5)

a=4, m=5
b=2, n=3

g=1
delta=2-4=-2
m'=5, n'=3
inverse(5 modulo 3)
 = inverse(2 modulo 3)
 = 2

t ≡ (-2)*2 = -4 ≡ 2 (mod 3)

L = 5*3 = 15
r = 4+5*2 = 14

x ≡ 14 (mod 15).
```

In Java, use `BigInteger.mod` to map negative values like `−4` to the nonnegative residue `2`.

### 4.3. Why Divide Out `g` Before Taking the Inverse?

`m*t≡delta (mod n)` can only be solved using the inverse of `m` modulo `n` when `gcd(m,n)=1`. When `g>1`, that inverse **does not exist**.

Therefore we check `g|delta`, then divide `m,n,delta` by `g`. Now `m'` and `n'` are coprime and have a valid inverse. You cannot skip dividing by `g` and call `modInverse` on the original `m,n`.

## 5. Extended Euclid and Modular Inverse

### 5.1. What Is a Modular Inverse?

Given an integer `a` and a positive modulus `m>1`, an integer `inv` is **an inverse of `a` modulo `m`** if:

```text
a*inv ≡ 1 (mod m).
```

An inverse exists **if and only if**:

```text
gcd(a,m)=1.
```

Examples:

```text
inverse(3 modulo 7)=5
3*5=15≡1(mod 7).

inverse(2 modulo 4) DOES NOT EXIST
because gcd(2,4)=2.
```

### 5.2. Bézout's Identity

The **extended Euclidean algorithm** returns:

```text
g = gcd(a,b)
x, y in Z
a*x + b*y = g.
```

If `g=1`:

```text
a*x + b*y = 1
=> a*x ≡ 1 (mod b)
=> x is an inverse of a modulo b.
```

Take `x mod b` to obtain the canonical inverse in `[0,b)`.

Example:

```text
30*(-1)+18*(2)=6
gcd(30,18)=6.
```

For the reduced moduli `m',n'`, we know `gcd=1`; if Extended Euclid returns coefficient `x` of `m'`, then `x mod n'` is the inverse needed.

### 5.3. Why Does the Code Use `BigInteger` Instead of `long`?

CRT can produce a period:

```text
M = lcm(m1,...,mk)
```

much larger than any individual modulus. With pairwise coprime moduli, the period is their product. Even if each modulus fits in `long`, their product can easily overflow `long`.

`BigInteger` supports exact addition, multiplication, division, `gcd`, and `mod` on arbitrarily large integers, bounded practically only by memory and time. The code avoids using a numeric sentinel such as `−1` or `Long.MAX_VALUE` to signal no solution: it uses **`Optional.empty()`** to represent an inconsistent system.

**Remember that `BigInteger` is immutable.** Methods `add`, `multiply`, `divide`, and `mod` return new instances; they do not mutate the receiver. `BigInteger.mod` requires a **positive** modulus.

## 6. Solving Multi-Equation Systems by Sequential Merging

For a system of many congruences, the simplest and most uniform algorithm **merges** one equation at a time into the running result.

Start with the empty system:

```text
current: x ≡ 0 (mod 1)
```

Because every integer is congruent to `0` modulo `1`, this state represents **zero constraints**.

For each congruence `x≡ai (mod mi)`:

1. Normalize `ai=ai mod mi`, verifying `mi>0`.
2. Merge `current` with the new congruence using the formula from Section 4.
3. If `gcd(current.modulus,mi)` does not divide the difference of residues, stop: **INCONSISTENT**.
4. If compatible, replace `current` with the canonical class modulo the `lcm` of the two moduli.

After all equations are processed, `current` represents **the exact set of all solutions**.

### 6.1. Full Pseudocode

```text
CRT_GENERAL(equations):
    current = (residue=0, modulus=1)

    for each (b,n) in equations:
        require n > 0
        b = b mod n

        (a,m) = current

        g = gcd(m,n)
        delta = b-a

        if delta is not divisible by g:
            return NO_SOLUTION

        mr = m/g
        nr = n/g

        if nr == 1:
            t = 0
        else:
            inv = inverse(mr modulo nr)
            t = ((delta/g)*inv) mod nr

        L = m*nr
        r = (a+m*t) mod L
        current = (r,L)

    return current
```

**No primality check on the moduli is needed.** CRT relies on `gcd` and compatibility, not on all moduli being prime.

### 6.2. Example Merging Three Non-Pairwise-Coprime Equations

System:

```text
x ≡ 2 (mod 6)
x ≡ 8 (mod 14)
x ≡ 2 (mod 15)
```

After the first two congruences:

```text
current: x ≡ 8 (mod 42)
```

Merge with `x≡2(mod 15)`:

```text
a=8,m=42
b=2,n=15

g=gcd(42,15)=3
delta=2-8=-6
-6 is divisible by 3 => compatible

mr=42/3=14
nr=15/3=5
d'=-6/3=-2

14*t ≡ -2 (mod 5)
4*t ≡ 3 (mod 5)
inverse(4 modulo 5)=4

t ≡ (-2)*4 = -8 ≡ 2 (mod 5)

L=42*5=210
r=8+42*2=92
```

Result:

```text
x ≡ 92 (mod 210)

92 mod 6  = 2
92 mod 14 = 8
92 mod 15 = 2
```

At the final step, the resulting modulus is **`210=lcm(6,14,15)`**, not `6×14×15=1260`.

### 6.3. Why Does Sequential Merging Never Lose Solutions?

Suppose `current` represents **all solutions** to the equations processed so far:

```text
x ≡ a (mod m)
```

An integer `x` satisfies the prior system **if and only if** `x` lies in `a mod m`. Adding `x≡b(mod n)` corresponds to taking the **intersection of two congruence classes**. The merge step computes that exact intersection (empty if incompatible, or a single class modulo `lcm` if compatible). Thus the new `current` remains equivalent to the entire prefix of equations.

By induction on the number of congruences, after the final iteration, the result is exact for the whole system. **This is why we can merge in a single pass without re-solving the system from scratch at each step.**

## 7. Proof That `g|b−a` Is Necessary and Sufficient

Consider:

```text
x ≡ a (mod m)
x ≡ b (mod n).
```

### 7.1. Necessity

If `x` is a solution, then there exist `s,t∈ℤ` such that:

```text
x=a+m*s=b+n*t

b-a=m*s-n*t.
```

`g=gcd(m,n)` divides both `m` and `n`, so it divides the right-hand side `m*s−n*t`. Thus:

```text
g | (b-a).
```

If this fails, the system **cannot possibly have a solution**.

### 7.2. Sufficiency

Suppose `g` divides `b−a`. Set `m'=m/g`, `n'=n/g`, `d'=(b−a)/g`. We have `gcd(m',n')=1`.

By Bézout's theorem, there exist `u,v∈ℤ`:

```text
m'*u + n'*v = 1.
```

Multiply both sides by `d'`:

```text
m'*(d'*u) + n'*(d'*v) = d'.
```

Take modulo `n'`:

```text
m'*(d'*u) ≡ d' (mod n').
```

Hence `t=d'*u` is a solution to the reduced congruence. Substituting `x=a+m*t` satisfies both `x≡a(mod m)` and `x≡b(mod n)`. The system **is solvable**.

### 7.3. Uniqueness Modulo `lcm`

If `x,y` are both solutions, both `m` and `n` divide `x−y`. Therefore:

```text
lcm(m,n) | (x-y).
```

Conversely, if `x` is a solution, every `x+k*lcm(m,n)` also satisfies both congruences. Therefore all solutions form **one class modulo `lcm`**, with a unique canonical representative in `[0,lcm)`.

### 7.4. Extension to the Entire System

A multi-equation system has a solution **if and only if** every pair of residues agrees modulo the `gcd` of their moduli:

```text
ai ≡ aj (mod gcd(mi,mj))
for all pairs i,j.
```

Sequential merging avoids testing all `O(k²)` pairs explicitly: at each step, it checks compatibility between the **already-merged class** and the new condition, then updates. Upon completion, the result is a single class modulo `lcm(m1,...,mk)`.

**Common misconception:** `gcd(m1,...,mk)=1` is **not sufficient** to apply the product formula or claim every residue tuple is solvable. You need **pairwise coprimality** for classical CRT, or the compatibility check of generalized CRT.

## 8. Important Boundary Cases

### 8.1. Modulus 1

```text
x ≡ 123 (mod 1)
x ≡ -999 (mod 1)
```

Every integer satisfies these because every residue normalizes to `0` modulo `1`. Merging both yields:

```text
x ≡ 0 (mod 1).
```

In the merge algorithm, when `n'=1`, pick `t=0` since the reduced congruence modulo `1` always holds.

### 8.2. Empty System

With no equations, **every integer** is valid. To preserve the same return type, we return:

```text
x ≡ 0 (mod 1).
```

This is a clean API convention. It does not mean an empty system only has the single solution `x=0`.

### 8.3. Equal Moduli

```text
x ≡ 17 (mod 12)
x ≡ -7 (mod 12)
```

Both canonical residues equal `5`:

```text
17 mod 12 = 5
-7 mod 12 = 5
```

So the system is compatible and returns:

```text
x ≡ 5 (mod 12).
```

Conversely:

```text
x ≡ 1 (mod 4)
x ≡ 2 (mod 4)
```

cannot both hold, so there is no solution.

### 8.4. One Modulus Divides Another

Example:

```text
x ≡ 5 (mod 12)
x ≡ 1 (mod 4)
```

Since `12` is divisible by `4` and `5 mod 4=1`, the mod-4 condition **adds no new constraint**. The result remains `x≡5(mod 12)`.

If the second condition were `x≡2(mod 4)`, they conflict: no solution exists.

### 8.5. Negative Residues or Residues Exceeding the Modulus

```text
x ≡ -1 (mod 5)  is equivalent to x ≡ 4 (mod 5)
x ≡ 17 (mod 12) is equivalent to x ≡ 5 (mod 12)
```

Normalization does not alter the solution set. You **do not** add a constraint `x≥0` to keep residues nonnegative; residue normalization simply picks a convenient representative for the same congruence class.

### 8.6. Modulus 0 or Negative

In mathematics, one might interpret "divisible by 0" differently or replace a negative modulus by its absolute value, but in **this algorithm and API definition**, we **accept only positive moduli**.

- `m=0`: rejected; never evaluate `BigInteger.mod(0)`.
- `m<0`: rejected at input; never silently convert to `|m|`.

Consistent conventions prevent subtle bugs in modulo and inverse calculations.

### 8.7. Counting Solutions Inside an Interval `[L,R]`

After obtaining `x≡r(mod M)`, all solutions have the form `r+kM`. To restrict to solutions inside `[L,R]`, find integers `k` such that:

```text
L <= r+k*M <= R.
```

Since `M>0`:

```text
ceil((L-r)/M) <= k <= floor((R-r)/M).
```

Count integers `k` in that range; if the lower bound exceeds the upper bound, there are zero solutions in the interval even when the general system is solvable.

**When coding:** Watch out that Java's integer division on negative numbers truncates **toward 0**, not mathematical floor/ceil. With `BigInteger`, write sign-aware `floorDiv/ceilDiv` helpers to compute the bounds; never simply evaluate `(L-r)/M` for negative values if exact bounds are required.

### 8.8. Finding the Smallest Positive Solution

Given canonical result `r∈[0,M)`:

- If `r>0`, the smallest positive integer solution is **`r`**.
- If `r=0`, the smallest positive integer solution is **`M`**, because `0` is not positive.

If the problem asks for **nonnegative**, the smallest solution is always `r`. Read carefully whether "positive" or "nonnegative" is required before printing.

## 9. Complete Java 17+ Program

Filename: **`ChineseRemainderTheoremDemo.java`**.

This implementation includes:

- `record Congruence(BigInteger residue, BigInteger modulus)`: validates positive modulus, normalizes residue into `[0,m)`.
- `extendedGcd(a,b)`: Extended Euclid returning nonnegative `gcd` and Bézout coefficients.
- `merge(first,second)`: generalized CRT for two classes; returns `Optional.empty()` if the `gcd` condition fails.
- `solve(List<Congruence>)`: starts from `x≡0(mod 1)`, merges all equations; returns one canonical class or empty.
- `verify(solution,equations)`: self-checks that the canonical solution satisfies every equation.
- `bruteSmall(equations)`: **independent oracle** for small systems, enumerating every `x` in `[0,lcm)` using `long` arithmetic; used only on small moduli guaranteed not to overflow.
- `randomizedCrossCheck()`: generates 800 random systems—half **guaranteed compatible** from a hidden witness, half completely random—and compares CRT against the brute-force oracle, covering empty systems, modulus `1`, duplicate moduli, shared-factor moduli, and negative residues.
- A `BigInteger` case with an **81-digit output modulus**, demonstrating avoidance of `long` overflow.

The code does not call `BigInteger.modInverse` directly: it derives the inverse from Extended Euclid to make the theoretical mechanism transparent.

### 9.1. Standalone Java 17 Code

```java
import java.math.BigInteger;
import java.util.*;

public class ChineseRemainderTheoremDemo {
    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger ONE = BigInteger.ONE;

    record Congruence(BigInteger residue, BigInteger modulus) {
        Congruence {
            Objects.requireNonNull(residue, "residue");
            Objects.requireNonNull(modulus, "modulus");
            if (modulus.signum() <= 0) {
                throw new IllegalArgumentException(
                        "modulus must be positive");
            }
            residue = residue.mod(modulus);
        }
    }

    record Bezout(BigInteger gcd, BigInteger x, BigInteger y) {}

    // Euclidean algorithm with Bezout coefficients:
    // a*x + b*y = gcd(a,b), gcd >= 0.
    static Bezout extendedGcd(BigInteger a, BigInteger b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        BigInteger oldR = a, r = b;
        BigInteger oldS = ONE, s = ZERO;
        BigInteger oldT = ZERO, t = ONE;

        while (!r.equals(ZERO)) {
            BigInteger quotient = oldR.divide(r);

            BigInteger nr = oldR.subtract(quotient.multiply(r));
            oldR = r;
            r = nr;

            BigInteger ns = oldS.subtract(
                    quotient.multiply(s));
            oldS = s;
            s = ns;

            BigInteger nt = oldT.subtract(
                    quotient.multiply(t));
            oldT = t;
            t = nt;
        }

        if (oldR.signum() < 0) {
            oldR = oldR.negate();
            oldS = oldS.negate();
            oldT = oldT.negate();
        }
        return new Bezout(oldR, oldS, oldT);
    }

    static Optional<Congruence> merge(
            Congruence first, Congruence second) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(second, "second");

        BigInteger a = first.residue();
        BigInteger m = first.modulus();
        BigInteger b = second.residue();
        BigInteger n = second.modulus();

        BigInteger g = m.gcd(n);
        BigInteger difference = b.subtract(a);
        if (!difference.mod(g).equals(ZERO)) {
            return Optional.empty();
        }

        BigInteger mReduced = m.divide(g);
        BigInteger nReduced = n.divide(g);
        BigInteger k;

        if (nReduced.equals(ONE)) {
            // No restriction on k modulo 1.
            k = ZERO;
        } else {
            Bezout bezout =
                    extendedGcd(mReduced, nReduced);
            if (!bezout.gcd().equals(ONE)) {
                throw new AssertionError(
                        "reduced moduli must be coprime");
            }
            BigInteger inverse =
                    bezout.x().mod(nReduced);
            k = difference.divide(g)
                    .multiply(inverse)
                    .mod(nReduced);
        }

        BigInteger lcm = m.multiply(nReduced);
        BigInteger answer = a.add(m.multiply(k)).mod(lcm);
        return Optional.of(new Congruence(answer, lcm));
    }

    static Optional<Congruence> solve(
            List<Congruence> equations) {
        Objects.requireNonNull(equations, "equations");

        // Empty system: every integer is valid, i.e. x=0 mod 1.
        Congruence current = new Congruence(ZERO, ONE);

        for (Congruence eq : equations) {
            Objects.requireNonNull(eq, "equation");
            Optional<Congruence> merged = merge(current, eq);
            if (merged.isEmpty()) {
                return Optional.empty();
            }
            current = merged.get();
        }
        return Optional.of(current);
    }

    static Congruence c(long residue, long modulus) {
        return new Congruence(
                BigInteger.valueOf(residue),
                BigInteger.valueOf(modulus));
    }

    static String display(Optional<Congruence> value) {
        return value.map(eq -> "x = " + eq.residue()
                        + " (mod " + eq.modulus() + ")")
                .orElse("INCONSISTENT");
    }

    static boolean verify(
            Congruence solution,
            List<Congruence> equations) {
        if (solution.residue().signum() < 0
                || solution.residue()
                        .compareTo(solution.modulus()) >= 0) {
            return false;
        }
        for (Congruence eq : equations) {
            if (!solution.residue().mod(eq.modulus())
                    .equals(eq.residue())) {
                return false;
            }
        }
        return true;
    }

    static long gcdSmall(long a, long b) {
        while (b != 0) {
            long remainder = a % b;
            a = b;
            b = remainder;
        }
        return Math.abs(a);
    }

    // Independent oracle: enumerate every x modulo the lcm.
    // Only use on small moduli, so long arithmetic is exact.
    static Optional<Congruence> bruteSmall(
            List<Congruence> equations) {
        long period = 1;
        for (Congruence eq : equations) {
            long mod = eq.modulus().longValueExact();
            period = Math.multiplyExact(
                    period / gcdSmall(period, mod), mod);
        }

        long answer = -1;
        for (long x = 0; x < period; x++) {
            boolean ok = true;
            for (Congruence eq : equations) {
                long mod = eq.modulus().longValueExact();
                long residue = eq.residue().longValueExact();
                if (x % mod != residue) {
                    ok = false;
                    break;
                }
            }
            if (ok) {
                if (answer != -1) {
                    throw new AssertionError(
                            "more than one answer modulo lcm");
                }
                answer = x;
            }
        }

        if (answer == -1) {
            return Optional.empty();
        }
        return Optional.of(c(answer, period));
    }

    static void randomizedCrossCheck() {
        Random rng = new Random(20261110L);
        for (int trial = 0; trial < 800; trial++) {
            int size = rng.nextInt(6);
            long witness = rng.nextInt(101) - 50;
            boolean guaranteedCompatible = rng.nextBoolean();
            List<Congruence> equations = new ArrayList<>();

            for (int i = 0; i < size; i++) {
                long mod = 1 + rng.nextInt(9);
                long raw = guaranteedCompatible
                        ? witness + mod * (rng.nextInt(9) - 4)
                        : rng.nextInt(101) - 50;
                equations.add(c(raw, mod));
            }

            Optional<Congruence> fast = solve(equations);
            Optional<Congruence> oracle = bruteSmall(equations);

            if (!fast.equals(oracle)) {
                throw new AssertionError(
                        "trial " + trial
                        + ", equations=" + equations
                        + ", fast=" + fast
                        + ", oracle=" + oracle);
            }
            if (fast.isPresent()
                    && !verify(fast.get(), equations)) {
                throw new AssertionError(
                        "verification failed trial " + trial);
            }
        }
        System.out.println(
                "Random brute-force cross-check: PASS (800 systems)");
    }

    public static void main(String[] args) {
        System.out.println(
                "Coprime: " + display(solve(List.of(
                        c(2, 3), c(3, 5), c(2, 7)))));

        System.out.println(
                "Noncoprime compatible: "
                        + display(solve(List.of(
                                c(2, 6), c(8, 14)))));

        System.out.println(
                "Noncoprime incompatible: "
                        + display(solve(List.of(
                                c(1, 6), c(2, 14)))));

        System.out.println(
                "Chained compatible: " + display(solve(List.of(
                        c(2, 6), c(8, 14), c(2, 15)))));

        System.out.println(
                "Negative residue: " + display(solve(List.of(
                        c(-1, 5), c(2, 3)))));

        System.out.println(
                "Normalized residue -1 mod 5: "
                        + c(-1, 5).residue());

        System.out.println(
                "Duplicate compatible: "
                        + display(solve(List.of(
                                c(17, 12), c(-7, 12)))));

        System.out.println(
                "Duplicate incompatible: "
                        + display(solve(List.of(
                                c(1, 4), c(2, 4)))));

        System.out.println(
                "Only modulus 1: "
                        + display(solve(List.of(
                                c(123, 1), c(-999, 1)))));

        System.out.println(
                "No equations: "
                        + display(solve(List.of())));

        Bezout bezout = extendedGcd(
                BigInteger.valueOf(30), BigInteger.valueOf(18));
        System.out.println(
                "Extended GCD: gcd=" + bezout.gcd()
                + ", 30*x+18*y="
                + BigInteger.valueOf(30).multiply(bezout.x())
                        .add(BigInteger.valueOf(18)
                                .multiply(bezout.y())));

        BigInteger pow = BigInteger.TEN.pow(40);
        BigInteger m = pow.add(BigInteger.valueOf(7));
        BigInteger n = pow.add(BigInteger.valueOf(19));
        BigInteger hidden = BigInteger.TEN.pow(75)
                .add(new BigInteger("12345678901234567890"));
        List<Congruence> big = List.of(
                new Congruence(hidden, m),
                new Congruence(hidden, n));
        Congruence solution = solve(big).orElseThrow();
        System.out.println(
                "BigInteger: coprime=" + m.gcd(n).equals(ONE)
                + ", verified=" + verify(solution, big)
                + ", modulusDigits="
                + solution.modulus().toString().length());

        try {
            c(1, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Zero modulus rejected: " + ex.getMessage());
        }

        try {
            c(1, -5);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Negative modulus rejected: "
                            + ex.getMessage());
        }

        randomizedCrossCheck();
    }
}
```

### 9.2. Compile and Run

Save all the code to **`ChineseRemainderTheoremDemo.java`**, using JDK 17 or later:

```bash
javac ChineseRemainderTheoremDemo.java
java ChineseRemainderTheoremDemo
```

**Exact stdout:**

```text
Coprime: x = 23 (mod 105)
Noncoprime compatible: x = 8 (mod 42)
Noncoprime incompatible: INCONSISTENT
Chained compatible: x = 92 (mod 210)
Negative residue: x = 14 (mod 15)
Normalized residue -1 mod 5: 4
Duplicate compatible: x = 5 (mod 12)
Duplicate incompatible: INCONSISTENT
Only modulus 1: x = 0 (mod 1)
No equations: x = 0 (mod 1)
Extended GCD: gcd=6, 30*x+18*y=6
BigInteger: coprime=true, verified=true, modulusDigits=81
Zero modulus rejected: modulus must be positive
Negative modulus rejected: modulus must be positive
Random brute-force cross-check: PASS (800 systems)
```

### 9.3. Explanation of Output and Tests

**Coprime:** With pairwise coprime moduli `3,5,7`, the result is `23` modulo `105`. Can be verified via the product formula in Section 2 or sequential merging in Section 6.

**Noncoprime compatible:** Moduli `6` and `14` have `gcd=2`; residue difference `8−2=6` is divisible by `2`, so a solution exists; canonical answer is `8` modulo `42`.

**Noncoprime incompatible:** Moduli `6` and `14` also have `gcd=2`, but `2−1=1` is not divisible by `2`; correctly returns `INCONSISTENT`.

**Chained compatible:** After merging the first two congruences, adding the mod-15 condition produces `92` modulo `210`, proving correctness beyond two equations.

**Negative residue / Normalized:** Residue `−1` modulo `5` normalizes to `4`. Combining with `x≡2(mod 3)` yields `x≡14(mod 15)`.

**Duplicate compatible:** Conditions `17 mod 12` and `−7 mod 12` represent the exact same class `5 mod 12`; the period is not doubled.

**Duplicate incompatible:** Different residues modulo `4` cannot hold simultaneously; reports inconsistent.

**Only modulus 1 / No equations:** Both represent **all integers** via `x≡0(mod 1)`; in the API, that is a valid solution rather than `INCONSISTENT`.

**Extended GCD:** Confirms coefficients `x,y` exist for `30x+18y=6`, matching `gcd(30,18)=6`.

**BigInteger:** Uses two coprime moduli around `10⁴⁰`; the `lcm` has **81 digits**, far exceeding `long`. Plugging the solution back into both equations gives `verified=true`.

**Zero/Negative modulus rejected:** Input policy rejects non-positive moduli with an explicit error message.

**Random brute-force cross-check:** A seeded generator creates **800 small systems**, each with 0–5 equations, moduli `1` to `9`, and possibly negative residues. Half are constructed from a hidden witness to guarantee consistency; the other half are purely random. The oracle computes the small `lcm` independently and **iterates every `x` from `0` to `lcm−1`**, testing every congruence directly. It also asserts that the canonical solution is **unique modulo `lcm`**. It then compares CRT's `Optional<Congruence>` against the brute-force answer and verifies the solution via `mod` on each equation. `PASS` is printed only if all systems match.

### 9.4. Why Does the Return Type Use `Optional`?

A solvable system with `r=0` is **different** from an inconsistent system. Using a sentinel like `0` to report error could be confused with a valid `x≡0(mod M)` solution. In Java:

```java
Optional<Congruence> result = solve(equations);
```

- `Optional.empty()`: the system has no solution.
- `Optional.of(Congruence(r,M))`: every `x=r+kM`, `k∈ℤ` is a solution.

Returning a custom struct with a `hasSolution` flag is also valid. The key is **never mixing an unsolvable state with a valid residue**.

## 10. Complexity Analysis

Let `k` be the number of congruences and `B` be **the maximum bit length of intermediate integers**, which can reach roughly the bit length of `lcm(m1,...,mk)`.

### 10.1. Not Searching One by One

Brute force finds a representative by scanning `x` from `0` to `L−1`, where `L=lcm` of all moduli; that takes at least `O(kL)` modular comparisons to test every congruence for each `x`. Since `L` can be enormous (e.g., 81 digits), brute force **is infeasible as a primary solver**.

Pairwise-merging CRT runs **`k` iterations**, each performing:

- One `gcd`.
- One divisibility check for compatibility.
- One Extended Euclid on reduced moduli (unless `n'=1`).
- A few `BigInteger` additions, subtractions, multiplications, divisions, and mods.

The number of Euclidean steps is `O(log max(m,n))` in standard arithmetic divisions. Yet we **must not** claim every `BigInteger` operation is `O(1)`: addition, multiplication, division, and `gcd` on `B`-bit integers have bit complexity depending on `B` and the JDK's multi-precision arithmetic algorithms.

Under the **unit-cost arithmetic model** (treating integer operations as `O(1)`), merging `k` congruences can be summarized qualitatively as:

```text
O(k * log M)
```

where `M` bounds the intermediate moduli. This describes Euclidean step counts, **not a tight bit-complexity bound for `BigInteger`**.

In practice, the program runs in polynomial time in the bit length of the inputs and scales with the size of the `lcm`, not linearly in the **numerical value** of the `lcm` like brute force.

### 10.2. Output Size

If pairwise coprime:

```text
M = product(mi)
log2(M) = sum log2(mi).
```

Thus the digits/bits of the output modulus can roughly equal the **sum** of the initial moduli sizes. You cannot assume the result always fits in `int/long`.

If not pairwise coprime:

```text
M = lcm(mi)
```

is often **smaller than the product**, sometimes drastically smaller when moduli repeat or divide one another.

### 10.3. Memory

The merge algorithm needs to hold only `current`, the incoming congruence, and intermediate variables, requiring `O(B)` bits beyond the input list for a constant number of large `BigInteger`s per step (depending on intermediate values). If storing all `k` input equations upfront, memory also includes the total bit size of the input `BigInteger`s.

The `bruteSmall` test helper is not part of a production solver; it exists solely for verification and scales with the numerical value of `lcm`.

## 11. Two Approaches and When to Use Each

| Scenario | Recommended approach |
| --- | --- |
| All moduli are pairwise coprime | Classical CRT via product `M` and `Mi⁻¹`, or pairwise merging |
| Moduli may repeat or share factors | **Generalized pairwise merging** with `gcd` and compatibility check |
| Only two congruences | Direct merge formula |
| Long system or streaming equations | Maintain `current` and merge one equation at a time |
| Result might overflow `long` | `BigInteger`; never cast to `long` blindly |
| Only checking consistency | Merge and short-circuit on the first conflict |
| Need solutions in `[L,R]` | After CRT, solve the inequalities for `k` in `r+kM` |
| Only counting solutions in an interval | Count integers `k` within `ceil/floor` bounds |
| Very small moduli for testing | Brute-force over one period as an oracle |
| Many systems sharing the same moduli | Partial precomputation possible depending on constraints; preserve compatibility checks if non-coprime |

### 11.1. Must We Use the Product Formula `M`?

No. The classical CRT product formula is clean and convenient when moduli are pairwise coprime. However, if a problem allows moduli with common factors, **generalized pairwise merging** is much safer because it:

- Automatically tests consistency.
- Does not require inverses between unreduced moduli.
- Automatically computes `lcm` instead of multiplying moduli blindly.
- Works identically on pairwise coprime moduli (where `g=1` at every step).

For pairwise coprime systems, both methods yield **the exact same congruence class**, differing only in intermediate representations before normalization.

### 11.2. Does Garner's Algorithm Replace Generalized CRT?

**Garner's algorithm** solves CRT using a mixed-radix representation, often used when moduli are pairwise coprime and you want to avoid forming a giant product in intermediate steps or reduce the answer modulo another target modulus. However, basic Garner still relies on pairwise inverses among the moduli, so it **does not natively handle inconsistent systems with shared-factor moduli**.

In this general setting, **gcd-aware merging** is the foundational method; Garner is an extension when its coprime assumptions are already verified.

## 12. Common Pitfalls

1. **Assuming every system of congruences has a solution.** When moduli share factors, residues can conflict.
2. **Checking only that the overall `gcd` of all moduli is `1` and applying classical CRT.** Classical CRT requires **pairwise** coprimality, not just global `gcd=1`.
3. **Forgetting to check `gcd(m,n)|(b−a)` when merging.** You can end up fabricating a bogus solution for an inconsistent system.
4. **Using `m*n` as the resulting modulus when moduli share factors.** The true period is `lcm=m*(n/g)`.
5. **Seeking the inverse of `m` mod `n` when `gcd(m,n)>1`.** That inverse does not exist.
6. **Forgetting to divide `m,n`, and `b−a` by `gcd` before inverting.** The reduced equation is wrong.
7. **Setting `m'=m/g` while still working modulo `n` instead of `n'=n/g`.** Produces the wrong `t`.
8. **Taking an inverse with `n'=1`.** A mod-1 congruence needs no inverse; set `t0=0`.
9. **Not normalizing negative residues.** In Java, `-1%5` evaluates to `−1`, not `4`.
10. **Using `BigInteger.remainder` while expecting a nonnegative result.** With negative inputs, use `BigInteger.mod` with a positive modulus.
11. **Calling `BigInteger.mod` with `modulus≤0`.** The API requires a positive divisor; validate inputs first.
12. **Reporting `x=23` as the unique solution over `ℤ`.** All solutions mod `105` are `23+105k`.
13. **Confusing smallest positive solution with smallest nonnegative solution.** If `r=0`, the smallest positive solution is `M`.
14. **Using `0` as a "no solution" sentinel.** `r=0` is a valid CRT answer.
15. **Using `−1` as a "no solution" sentinel when negative solutions exist.** Use `Optional` or an explicit flag.
16. **Silently flipping negative moduli to positive when the API contract rejects them.** Follow the input contract.
17. **Forgetting the modulus-1 edge case.** A mod-1 constraint holds unconditionally and creates no conflict.
18. **Forgetting the empty-system case.** Logically, zero constraints allow every integer.
19. **Assuming equal moduli always conflict.** If their normalized residues match, they represent the same constraint.
20. **Assuming equal moduli are always compatible.** If normalized residues differ, the system has no solution.
21. **Forgetting the final modulo normalization of `r`.** Always reduce `r` into `[0,L)` rather than leaving an arbitrary negative/large intermediate value.
22. **Using `int` or `long` for large modulus products.** Can overflow even when each `mi` fits in `long`.
23. **Computing `m*n/g` in `long` and overflowing before dividing by `g`.** In `long`, divide before multiplying and check overflow; `BigInteger` is safer.
24. **Catching an arithmetic error and printing `INCONSISTENT`.** Implementation overflow does not prove the system has no solution.
25. **Assuming modular inverses always exist.** They require `gcd=1` (for modulus `>1`).
26. **Confusing Bézout coefficient `x` with the final CRT solution.** The inverse only solves for `t` in `x=a+m*t`.
27. **Not verifying the solution against every original congruence.** Misses sign, `gcd`, and normalization bugs.
28. **Using a `for x = 0..product` loop as the primary solver.** Infeasible when the period is large.
29. **Treating brute force on small tests as a theoretical proof.** It is testing; correctness comes from `gcd` and Bézout proofs.
30. **Confusing `lcm` with `gcd`.** `gcd` checks compatibility; `lcm` is the solution period.
31. **Subtracting residues in the wrong order without adjusting the `t` formula.** With `x=a+m*t`, `delta=b−a`; reversing it requires adapting the entire formula.
32. **Believing CRT only applies to prime moduli.** Pairwise coprime suffices for classical CRT, and generalized CRT even allows shared factors.
33. **Using Java's default integer division for `ceil/floor` on negative `k`.** Handle rounding mathematically.
34. **Counting solutions over `ℤ` as finite.** If solvable with positive moduli, there are infinitely many integer solutions, with one unique canonical representative per period.
35. **Concluding the resulting `lcm` equals the product despite duplicate moduli.** For `m=n`, `lcm=m`, not `m²`.
36. **Skipping compatibility checks after merging two equations when adding a third.** Always test against `current` (with the accumulated `lcm` modulus).
37. **Comparing unnormalized raw residues with `==`.** Different integers can belong to the same congruence class mod `m`.
38. **Forgetting `BigInteger` immutability.** `a.add(b)` does not modify `a`; capture the return value.
39. **Misreading every mod-1 equation as `x=0`.** It imposes no constraint on `x`; `x≡0(mod 1)` represents all integers.
40. **Testing only coprime systems.** Most generalized CRT bugs hide in `gcd>1`, duplicate moduli, negative residues, and unsolvable cases.

## 13. Practice Exercises with Answers

**Exercise 1.** What does `x≡a(mod m)` mean?

**Answer:** `m` divides `x−a`, i.e., there exists `k∈ℤ` such that `x=a+k*m`.

**Exercise 2.** What does residue `−1` modulo `5` normalize to?

**Answer:** `4`, since `−1≡4(mod 5)`.

**Exercise 3.** What condition guarantees classical CRT always has a solution for any residues?

**Answer:** The moduli are **pairwise coprime**.

**Exercise 4.** Does `gcd(6,10,15)=1` suffice to prove the moduli are pairwise coprime?

**Answer:** No; `gcd(6,10)=2`, so the set is not pairwise coprime.

**Exercise 5.** Solve `x≡2(mod 3), x≡3(mod 5), x≡2(mod 7)`.

**Answer:** `x≡23(mod 105)`.

**Exercise 6.** For Exercise 5, list the three smallest nonnegative solutions.

**Answer:** `23, 128, 233`.

**Exercise 7.** What is the solvability condition for two congruences `x≡a(mod m)`, `x≡b(mod n)`?

**Answer:** `gcd(m,n)|(b−a)`.

**Exercise 8.** What is the solution period of two compatible congruences?

**Answer:** `lcm(m,n) = m*(n/gcd(m,n))`.

**Exercise 9.** Solve `x≡2(mod 6), x≡8(mod 14)`.

**Answer:** `x≡8(mod 42)`.

**Exercise 10.** Why is `x≡1(mod 6), x≡2(mod 14)` unsolvable?

**Answer:** `gcd(6,14)=2` does not divide `2−1=1`.

**Exercise 11.** With `m=6, n=14, g=2`, what is the modulus of the reduced congruence for `t`?

**Answer:** `n'=14/2=7`; from `x=a+6t`, we solve `(6/2)t≡(b−a)/2(mod 7)`.

**Exercise 12.** What is the inverse of `3` modulo `7`?

**Answer:** `5`, because `3×5=15≡1(mod 7)`.

**Exercise 13.** Does the inverse of `2` modulo `4` exist?

**Answer:** No, because `gcd(2,4)=2`.

**Exercise 14.** Solve `x≡−1(mod 5), x≡2(mod 3)`.

**Answer:** `x≡14(mod 15)`.

**Exercise 15.** Solve the three-equation system `x≡2(mod 6), x≡8(mod 14), x≡2(mod 15)`.

**Answer:** `x≡92(mod 210)`.

**Exercise 16.** Given `x≡17(mod 12)` and `x≡−7(mod 12)`, is the system solvable?

**Answer:** Yes, both reduce to `x≡5(mod 12)`.

**Exercise 17.** Given `x≡1(mod 4)` and `x≡2(mod 4)`, is the system solvable?

**Answer:** No.

**Exercise 18.** What is the solution set of `x≡123(mod 1)`?

**Answer:** All integers, representable as `x≡0(mod 1)`.

**Exercise 19.** How does the solver represent an empty system?

**Answer:** `x≡0(mod 1)`, meaning every integer is accepted.

**Exercise 20.** If a system yields `x≡0(mod 18)`, what is the **smallest positive integer** solution?

**Answer:** `18`; the smallest nonnegative solution is `0`.

**Exercise 21.** Given `x≡5(mod 12)` and `x≡1(mod 4)`, what is the result?

**Answer:** `x≡5(mod 12)`, because the mod-4 condition is already implied by the mod-12 condition.

**Exercise 22.** Given `x≡5(mod 12)` and `x≡2(mod 4)`, what is the result?

**Answer:** No solution, since `5 mod 4=1` differs from `2`.

**Exercise 23.** Why does `Mi=M/mi` have an inverse modulo `mi` in the classical CRT product formula?

**Answer:** Because the moduli are pairwise coprime, so `gcd(Mi,mi)=1`.

**Exercise 24.** Write the classical CRT solution formula.

**Answer:** `x≡Σ ai*Mi*inv(Mi mod mi) (mod M)`, `M=∏mi`, `Mi=M/mi`; any `mi=1` equation can be skipped.

**Exercise 25.** What does Extended Euclid return besides `gcd`?

**Answer:** Two integer coefficients `x,y` satisfying `ax+by=gcd(a,b)`.

**Exercise 26.** Why does Bézout's coefficient of `a` serve as an inverse modulo `m` when `gcd(a,m)=1`?

**Answer:** From `ax+my=1`, taking modulo `m` gives `ax≡1(mod m)`.

**Exercise 27.** Moduli `6` and `14` have product `84` but `lcm` `42`; why does CRT return modulo `42`?

**Answer:** The difference between any two solutions must be divisible by both `6` and `14`, hence by `lcm=42`; that is the smallest positive period, not the product `84`.

**Exercise 28.** Why not use `Long.MAX_VALUE` as a "no solution" sentinel?

**Answer:** Valid residues/results can be very large; unsolvable states should be represented via `Optional.empty` or a dedicated flag.

**Exercise 29.** Why is Java `BigInteger` helpful in CRT?

**Answer:** The `lcm` or product of moduli can exceed 64 bits, and `BigInteger` keeps integer arithmetic exact.

**Exercise 30.** If a system returns `x≡7(mod 20)`, how many solutions lie in `[0,100]`?

**Answer:** 5 solutions: `7, 27, 47, 67, 87`.

**Exercise 31.** If a system returns `x≡0(mod 10)`, how many positive integer solutions are at most `50`?

**Answer:** 5 solutions: `10, 20, 30, 40, 50`.

**Exercise 32.** Formula for selecting `k` so `r+kM` lies in `[L,R]`?

**Answer:** `ceil((L−r)/M)≤k≤floor((R−r)/M)` for `M>0`; handle negative rounding accurately.

**Exercise 33.** To test the solver on small moduli without reusing the CRT formula, what can you do?

**Answer:** Compute the small `lcm` and test every `x` in `[0,lcm)` against each congruence's remainder; compare against the solver's output.

**Exercise 34.** Can you conclude a system is unsolvable or always solvable just from `gcd(m1,...,mk)=1`?

**Answer:** No. Global `gcd=1` neither guarantees pairwise coprimality nor compatibility across all pairs; check residue compatibility directly.

**Exercise 35.** After merging two compatible congruences, why don't you need to keep both original congruences?

**Answer:** Because `x≡r(mod lcm)` describes **the exact intersection of both solution sets** and can act as a single constraint for subsequent steps.

## 14. Pre-Submission Checklist

| Item | Self-check question |
| --- | --- |
| Input domain | Have all moduli been validated positive? |
| Normalization | Are negative residues brought into `[0,m)`? |
| Classical case | Are the moduli genuinely **pairwise** coprime? |
| General merge | Is `g=gcd(m,n)` computed properly? |
| Compatibility | Did you check whether `g` divides `b−a`? |
| Reduction | Did you use `m'=m/g`, `n'=n/g`, `d'=(b−a)/g`? |
| Inverse | Is the inverse taken only after `gcd(m',n')=1` and `n'>1`? |
| Modulus 1 | Is `n'=1` handled without taking an inverse? |
| Period | Did you use `lcm=m*(n/g)` rather than `m*n` when `g>1`? |
| Canonical residue | Is `r` reduced into `[0,lcm)`? |
| Overflow | Do you use `BigInteger` or proven bounds and overflow checks? |
| No solution | Is the unsolvable state clearly separated from valid residue `0`? |
| Empty system | Is the `x≡0(mod 1)` convention clearly understood? |
| Solution set | Did you specify all solutions `x=r+kM`, `k∈ℤ`? |
| Verification | Did you plug `r` back into **all** equations? |
| Testing | Did you test coprime, noncoprime, inconsistent, negative residues, mod 1, duplicate moduli? |
| Interval bounds | When restricting to `[L,R]`, are `ceil/floor` exact for negative values too? |

## Conclusion

The **Chinese Remainder Theorem** collapses a system of congruences into **a single congruence class**, provided the constraints are compatible.

- With **pairwise coprime moduli**, a solution always exists for any residues; the resulting period is **the product of the moduli**, with a direct construction via modular inverses.
- With **moduli that may share factors**, two congruences `x≡a(mod m)` and `x≡b(mod n)` merge **if and only if `gcd(m,n) | (b−a)`**; when compatible, the period is **`lcm(m,n)`**.
- Solve multi-equation systems by **starting at `x≡0(mod 1)` and merging one equation at a time**. Each step maintains the exact intersection of the processed solution sets; any conflict means the whole system has no solution.
- Use **Extended Euclid** to compute the inverse after `gcd` reduction, and use **`BigInteger`** to prevent overflow from corrupting results.

Always present solutions as **`x≡r(mod M)`, `0≤r<M`**, or **INCONSISTENT**, and remember that `x=r+kM` for all `k∈ℤ` represents **the full solution set**. Mastering the `gcd` compatibility condition and pairwise merging suffices for nearly all CRT problems in algorithmic programming, even when moduli repeat, share common divisors, or grow very large.
