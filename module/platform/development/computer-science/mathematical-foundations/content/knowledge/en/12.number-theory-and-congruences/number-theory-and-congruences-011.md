# Systems of congruences and the Chinese Remainder Theorem

In the chapter **Number Theory and Modular Arithmetic**, this lesson presents how to solve a system consisting of multiple congruence conditions and how the Chinese Remainder Theorem guarantees that a solution exists while determining a unique solution modulo an appropriate modulus. The core idea is to combine multiple pieces of remainder information into a single common congruence class, rather than searching for integers by trial and error.

This lesson belongs to the module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; it also develops the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Systems of congruences appear in computer arithmetic, number representations, modular computation, period synchronization, consistency checking, and certain cryptographic algorithms.

After this lesson, learners can:

- Interpret a system of congruences as a set of remainder constraints on the same integer.
- State the Chinese Remainder Theorem for pairwise coprime moduli.
- Compute the solution by constructing modular inverse coefficients.
- Prove uniqueness of the solution modulo the product of the moduli.
- Solve a system of two congruences with non-coprime moduli using the greatest common divisor condition.
- Recognize an inconsistent system of congruences and determine the modulus of the solution in the general case.
- Implement the solving procedure using the extended Euclidean algorithm and modular operations.
- Apply systems of congruences to reconstruct numbers and combine cycles.

## 1. Review of congruence

Let `n>0` be an integer. Two integers `a` and `b` are called **congruent modulo `n`**, denoted:

\[
a\equiv b\pmod n,
\]

if `n` divides the difference `a-b`, or:

\[
n\mid(a-b).
\]

This is equivalent to `a` and `b` having the same remainder when divided by `n`.

Example:

\[
23\equiv 2\pmod 7,
\]

because `23-2=21` is divisible by 7.

A congruence class modulo `n` consists of all integers with the same remainder. We can choose a representative from `0,1,...,n-1`. Thus every integer belongs to exactly one of the `n` congruence classes modulo `n`.

Addition, subtraction, and multiplication preserve congruence:

\[
a\equiv b\pmod n,\quad c\equiv d\pmod n
\]

then:

\[
a+c\equiv b+d\pmod n,
\]

\[
a-c\equiv b-d\pmod n,
\]

\[
ac\equiv bd\pmod n.
\]

Thanks to these properties, we can transform a system of congruences using modular algebra while preserving the solution set.

## 2. What is a system of congruences?

A **system of congruences** is a set of congruence conditions that the same integer `x` must satisfy. Example:

\[
\begin{cases}
x\equiv 2\pmod 3,\\
x\equiv 3\pmod 5,\\
x\equiv 2\pmod 7.
\end{cases}
\]

We need to find an integer `x` that has remainder 2 when divided by 3, remainder 3 when divided by 5, and remainder 2 when divided by 7.

Each congruence equation defines a class of integers:

- `x ≡ 2 (mod 3)` means `x` belongs to the class `2 mod 3`.
- `x ≡ 3 (mod 5)` means `x` belongs to the class `3 mod 5`.
- `x ≡ 2 (mod 7)` means `x` belongs to the class `2 mod 7`.

A solution of the system is an integer lying simultaneously in all of those classes. If one solution `x₀` is found, other solutions can be `x₀` plus or minus an appropriate multiple of the moduli.

## 3. The Chinese Remainder Theorem

The **Chinese Remainder Theorem** (*CRT*) states:

Given positive integers `n₁,n₂,...,nₖ` that are pairwise coprime, meaning:

\[
\gcd(n_i,n_j)=1\quad\text{for all }i\ne j.
\]

For any integers `a₁,a₂,...,aₖ`, the system:

\[
\begin{cases}
x\equiv a_1\pmod{n_1},\\
x\equiv a_2\pmod{n_2},\\
\quad\vdots\\
x\equiv a_k\pmod{n_k}
\end{cases}
\]

has a solution, and the solution is unique modulo the product:

\[
N=n_1n_2\cdots n_k.
\]

In other words, there exists a congruence class modulo `N` containing all solutions of the system. If `x₀` is one solution, then all integer solutions have the form:

\[
x=x_0+tN,\qquad t\in\mathbb Z.
\]

The pairwise coprime condition ensures the theorem holds for any tuple of remainders. If the moduli are not pairwise coprime, the system may still have solutions, but one must check the compatibility condition between the remainders.

## 4. Intuitive example: solving a system of three congruences

Consider:

\[
\begin{cases}
x\equiv 2\pmod 3,\\
x\equiv 3\pmod 5,\\
x\equiv 2\pmod 7.
\end{cases}
\]

The moduli `3`, `5`, `7` are pairwise coprime. Their product is:

\[
N=3\cdot5\cdot7=105.
\]

Testing numbers of the form `2,5,8,11,...` to satisfy the first condition, and then checking the remaining two conditions, we find `23`:

\[
23\equiv2\pmod3,
\]

\[
23\equiv3\pmod5,
\]

\[
23\equiv2\pmod7.
\]

By CRT, the unique solution modulo 105 is:

\[
\boxed{x\equiv23\pmod{105}.}
\]

Therefore all integer solutions are `23+105t` with `t∈ℤ`. Direct-checking examples help understand the result; the following sections present a systematic way to construct the solution without testing numbers one by one.

## 5. Formula for constructing a solution via CRT

For pairwise coprime moduli `n₁,...,nₖ`, set:

\[
N=n_1n_2\cdots n_k,
\qquad
N_i=\frac{N}{n_i}.
\]

Since the moduli are pairwise coprime, we have:

\[
\gcd(N_i,n_i)=1.
\]

Therefore, there exists a modular inverse of `Nᵢ` modulo `nᵢ`. Denote by `uᵢ` the number satisfying:

\[
N_i u_i\equiv1\pmod{n_i}.
\]

We construct:

\[
x_0=\sum_{i=1}^{k}a_iN_i u_i.
\]

Then we can take the remainder of `x₀` modulo `N` to obtain a representative in the range `0≤x₀<N`.

### Why does the formula work?

Consider the formula modulo an arbitrary modulus `nⱼ`.

- For terms with index `i≠j`, `Nᵢ=N/nᵢ` contains the factor `nⱼ`, so `Nᵢ≡0 (mod nⱼ)`.
- For the term with index `i=j`, we chose `uⱼ` such that `Nⱼuⱼ≡1 (mod nⱼ)`.

Therefore:

\[
x_0=\sum_{i=1}^{k}a_iN_i u_i
\equiv a_j\pmod{n_j}.
\]

This holds for every `j`, so `x₀` satisfies the entire system.

### Why is the solution unique modulo `N`?

Suppose `x` and `y` are both solutions. Then for every `i`:

\[
x\equiv a_i\equiv y\pmod{n_i},
\]

so `nᵢ | (x-y)`. Since the `nᵢ` are pairwise coprime, the product `N` also divides `x-y`:

\[
N\mid(x-y).
\]

Hence `x≡y (mod N)`. Thus any two solutions belong to the same congruence class modulo `N`; the solution is unique modulo this modulus.

## 6. Computing the solution by formula: example modulo 3, 5, and 7

Returning to the system:

\[
\begin{cases}
x\equiv2\pmod3,\\
x\equiv3\pmod5,\\
x\equiv2\pmod7.
\end{cases}
\]

We have `N=105`. The components:

\[
N_1=105/3=35,\quad
N_2=105/5=21,\quad
N_3=105/7=15.
\]

Find inverses:

| Modulus `nᵢ` | `Nᵢ` | `Nᵢ mod nᵢ` | Inverse `uᵢ` |
|---:|---:|---:|---:|
| 3 | 35 | 2 | 2, since `2·2 ≡ 1 (mod 3)` |
| 5 | 21 | 1 | 1, since `1·1 ≡ 1 (mod 5)` |
| 7 | 15 | 1 | 1, since `1·1 ≡ 1 (mod 7)` |

Apply the formula:

\[
\begin{aligned}
x_0
&=2\cdot35\cdot2+3\cdot21\cdot1+2\cdot15\cdot1\\
&=140+63+30\\
&=233.
\end{aligned}
\]

Reduce modulo `105`:

\[
233\equiv23\pmod{105}.
\]

Thus the solution is:

\[
\boxed{x\equiv23\pmod{105}.}
\]

## 7. Finding modular inverses using the extended Euclidean algorithm

In the CRT formula, we need to find `u` such that:

\[
a\cdot u\equiv1\pmod n.
\]

The modular inverse `a⁻¹ mod n` exists if and only if:

\[
\gcd(a,n)=1.
\]

The extended Euclidean algorithm finds integers `s,t` such that:

\[
as+nt=\gcd(a,n).
\]

If `gcd(a,n)=1`, we have:

\[
as+nt=1\quad\Rightarrow\quad as\equiv1\pmod n.
\]

Therefore `s mod n` is the inverse of `a` modulo `n`.

### Example of finding an inverse

Find the inverse of `35` modulo `3`. Since `35≡2 (mod 3)` and `2·2=4≡1 (mod 3)`, the inverse is `2`.

For a larger example, find the inverse of `11` modulo `26`:

\[
26=2\cdot11+4,
\]

\[
11=2\cdot4+3,
\]

\[
4=1\cdot3+1.
\]

Back-substitute:

\[
1=4-3=4-(11-2\cdot4)=3\cdot4-11,
\]

\[
1=3(26-2\cdot11)-11=3\cdot26-7\cdot11.
\]

Therefore:

\[
-7\cdot11\equiv1\pmod{26},
\]

so the inverse of `11` modulo `26` is `-7 mod 26 = 19`.

Check:

\[
11\cdot19=209=8\cdot26+1.
\]

## 8. System of two congruences with non-coprime moduli

The basic form of CRT requires pairwise coprime moduli. For arbitrary two moduli `m,n`, the system:

\[
\begin{cases}
x\equiv a\pmod m,\\
x\equiv b\pmod n
\end{cases}
\]

has a solution if and only if:

\[
\boxed{a\equiv b\pmod{\gcd(m,n)}.}
\]

In other words, if `d=gcd(m,n)`, then `d | (b-a)` is required. When this condition holds, the solution is unique modulo:

\[
\operatorname{lcm}(m,n)=\frac{mn}{d}.
\]

### Proof of necessity

If `x` is a solution, then:

\[
x\equiv a\pmod m,\qquad x\equiv b\pmod n.
\]

Since `d` divides `m` and `n`, from the two congruences it follows that:

\[
x\equiv a\pmod d,\qquad x\equiv b\pmod d.
\]

Hence `a≡b (mod d)`, i.e., `d | (b-a)`.

### Proof of sufficiency and how to solve

Write `x=a+mt`. Substitute into the second congruence:

\[
a+mt\equiv b\pmod n,
\]

so:

\[
mt\equiv b-a\pmod n.
\]

Set `d=gcd(m,n)`. If `d | (b-a)`, divide both the coefficient and the modulus by `d`:

\[
\frac md t\equiv\frac{b-a}{d}\pmod{\frac nd}.
\]

Since `gcd(m/d,n/d)=1`, the coefficient `m/d` has an inverse modulo `n/d`. Therefore `t` can be found, and from there `x` can be found. Any two solutions must differ by a multiple of both `m` and `n`, i.e., differ by a multiple of `lcm(m,n)`, so the solution is unique modulo the least common multiple.

## 9. Example of a system with non-coprime moduli that still has solutions

Consider:

\[
\begin{cases}
x\equiv2\pmod6,\\
x\equiv5\pmod9.
\end{cases}
\]

We have:

\[
d=\gcd(6,9)=3.
\]

The two remainders are compatible because `2≡5 (mod 3)`. We solve by setting:

\[
x=2+6t.
\]

Substitute into the modulo 9 condition:

\[
2+6t\equiv5\pmod9
\]

\[
6t\equiv3\pmod9.
\]

Divide by 3:

\[
2t\equiv1\pmod3.
\]

The inverse of 2 modulo 3 is 2, so:

\[
t\equiv2\pmod3.
\]

Set `t=2+3k`, which gives:

\[
x=2+6(2+3k)=14+18k.
\]

Thus:

\[
\boxed{x\equiv14\pmod{18}.}
\]

Check: `14 mod 6 = 2`, `14 mod 9 = 5`. Any other solution differs from `14` by a multiple of `18=lcm(6,9)`.

## 10. Example of a system with no solution

Consider:

\[
\begin{cases}
x\equiv1\pmod6,\\
x\equiv2\pmod9.
\end{cases}
\]

We still have `gcd(6,9)=3`, but:

\[
1\not\equiv2\pmod3.
\]

If a number `x` satisfied the system, from the first condition we would have `x≡1 (mod 3)`; from the second condition we would have `x≡2 (mod 3)`. A number cannot simultaneously have two different remainders modulo 3. Therefore the system has no solution.

This example shows that one cannot apply the basic CRT formula to arbitrary moduli while ignoring the compatibility condition.

## 11. General form with multiple non-pairwise coprime moduli

Consider the system:

\[
x\equiv a_i\pmod{n_i},\qquad i=1,2,\ldots,k.
\]

For arbitrary positive moduli, the system has a solution if and only if every pair of conditions is compatible:

\[
\boxed{a_i\equiv a_j\pmod{\gcd(n_i,n_j)}
\quad\text{for all }i,j.}
\]

If solutions exist, the solution is unique modulo the least common multiple of all moduli:

\[
L=\operatorname{lcm}(n_1,n_2,\ldots,n_k).
\]

A system with multiple moduli can be solved by combining two congruences sequentially:

1. Solve the first two conditions to obtain an equivalent congruence modulo `lcm(n₁,n₂)`.
2. Combine the newly obtained congruence with the third condition.
3. Continue until all conditions have been processed.

At each step, the greatest common divisor condition must be checked. If it is not satisfied, the original system has no solution. If every step succeeds, the final result is a single congruence modulo the least common multiple of all moduli.

For multiple moduli, sequential combination is a direct computational method that is easy to implement. Pairwise compatibility is the general existence criterion; it must not be replaced by the assumption that the moduli must be pairwise coprime, because that is only a simpler sufficient condition of the basic theorem.

## 12. Algorithms for solving systems of congruences

For pairwise coprime moduli, the CRT formula can be implemented as follows:

```text
chineseRemainder(residues, moduli):
    N = tích tất cả moduli
    x = 0

    for i từ 1 đến k:
        Ni = N / moduli[i]
        ui = nghịch đảo modulo của Ni theo moduli[i]
        x = x + residues[i] * Ni * ui

    return x mod N
```

The inverse `uᵢ` is found using the extended Euclidean algorithm. The pairwise coprime condition on the moduli guarantees each inverse exists.

For moduli that are not pairwise coprime, one can use the pairwise combination algorithm:

```text
combine(a, m, b, n):
    d = gcd(m, n)
    if (b - a) is not divisible by d:
        return NO_SOLUTION

    m1 = m / d
    n1 = n / d
    delta = (b - a) / d
    t = delta * inverse(m1 modulo n1) modulo n1

    modulus = m * n1
    result = (a + m * t) modulo modulus
    return (result, modulus)
```

In the case `n1=1`, the second condition is already implied by the first condition after accounting for the common divisor; one can choose `t=0` and keep the resulting modulus equal to `m`. In a general implementation, this case should be handled separately to avoid calling a modulo-1 inverse function under library conventions that do not support it.

To solve a system of multiple conditions, initialize the current solution from the first condition and then call `combine` with each subsequent condition. After each step, the current modulus is the least common multiple of the combined moduli.

## 13. Complexity and implementation notes

With `k` pairwise coprime moduli, the CRT formula requires:

- Computing the product `N`.
- Performing `k` divisions to obtain `Nᵢ`.
- Finding `k` modular inverses using extended Euclid.
- Computing a sum of `k` terms and reducing modulo `N`.

The number of arithmetic operations is linear in `k` if integer operations are treated as unit cost. In practice, the cost depends on the number of bits of the moduli and intermediate values; integers can become much larger than the size of each original modulus.

Some notes:

- Normalize remainders into `0≤aᵢ<nᵢ` to make results easy to read, though negative remainders can still be handled using normalized modulo.
- Use sufficiently wide integers or arbitrary-precision integers to avoid overflow when computing the product `N` and the CRT sum.
- Do not use ordinary integer division in place of modular division unless divisibility has been proved.
- Compute a modular inverse only when the greatest common divisor equals 1.
- Re-verify the final solution by substituting it into all original congruences.
- For large moduli, reduce modular products step by step to bound the size of intermediate numbers.

## 14. Applications of the Chinese Remainder Theorem

### 14.1. Reconstructing numbers from remainders

Suppose an integer `x` is known to lie in `0≤x<N`, and its remainders with respect to pairwise coprime moduli are also known. CRT allows uniquely reconstructing `x` in that range.

For example, if it is known that:

\[
x\equiv2\pmod3,\quad
x\equiv3\pmod5,\quad
x\equiv2\pmod7,
\]

then the unique number in `[0,105)` satisfying them is `23`.

### 14.2. Combining cycles

An event repeating every `m` time units can be described by the condition `t≡a (mod m)`. Another event repeating every `n` units can be described by `t≡b (mod n)`. Solving the system of congruences finds the times when both conditions hold simultaneously.

If `m,n` are coprime, there is always a class of coinciding times modulo `mn`. If not, one must check whether the two remainders agree modulo `gcd(m,n)`. If they do not agree, the two cycles never reach the specified phases together.

### 14.3. Modular arithmetic computation

When a large modulus is factored into pairwise coprime factors, computations can be performed separately under each smaller modulus and then the results combined using CRT. This can reduce the cost of certain big-integer computations.

### 14.4. Cryptography and efficient computation

Some cryptosystems and arithmetic algorithms use CRT to speed up computations modulo a composite number. For example, in some RSA implementations, modular exponentiation is performed separately with respect to the prime factors and then the results are combined. Practical implementations must also handle security issues, error checking, and timing leakage; the number-theoretic theorem only provides the mathematical basis for the combination step.

## 15. Common mistakes

| Mistake | Why is it wrong or incomplete? | How to fix |
|---|---|---|
| Applying basic CRT to arbitrary moduli | The basic form of the theorem requires pairwise coprime moduli | Check pairwise coprimality or use generalized CRT |
| Thinking a system with moduli having a common divisor greater than 1 always has no solution | Remainders can still be compatible modulo the common divisor | Check `a≡b (mod gcd(m,n))` |
| Forgetting to prove uniqueness of the solution | Finding one solution does not determine the other solutions | Prove the difference of two solutions is divisible by all moduli and hence by the product or least common multiple |
| Searching for an inverse when two numbers are not coprime | The modular inverse does not exist | Check `gcd(a,n)=1` first |
| Confusing the product of moduli with the least common multiple in the general case | When moduli are not pairwise coprime, the product can be much larger than the solution period | Use `lcm` of the moduli |
| Dividing a congruence by a number unconditionally | Can alter the solution set | Only divide both coefficient and modulus when the common divisor divides the remainder; then check the new modulus |
| Using integers of insufficient width | Intermediate products and sums may overflow | Use sufficiently wide numeric types or arbitrary-precision integers, reducing modulo step by step |
| Not checking the final solution | Errors in computing inverses or normalizing remainders may go undetected | Substitute the solution into each original congruence |

## 16. Procedure for solving a system of congruences

When encountering the system:

\[
x\equiv a_i\pmod{n_i},\qquad i=1,\ldots,k,
\]

carry out:

1. **Normalize the data:** convert moduli to positive integers and normalize remainders if needed.
2. **Check the moduli:** determine whether they are pairwise coprime.
3. **If pairwise coprime:** apply basic CRT, compute `N`, `Nᵢ`, and inverses `uᵢ`.
4. **If not pairwise coprime:** check compatibility conditions modulo common divisors; combine pairwise using extended Euclid.
5. **Compute the representative solution:** reduce the solution by the corresponding product or least common multiple.
6. **Determine all solutions:** write `x=x₀+tM`, where `M` is the unique modulus of the solution.
7. **Verify:** substitute `x₀` into each original congruence condition.

Before concluding, ask yourself:

- Are the moduli positive?
- Is the pairwise coprimality condition actually true?
- If the moduli share a common divisor, are the remainders compatible modulo that common divisor?
- Were modular inverses computed under the condition gcd equals 1?
- Is the modulus of the solution the product or the least common multiple?
- Has the result been verified across the entire system?

## 17. Key takeaways

- A system of congruences requires the same integer to satisfy multiple remainder conditions.
- If the moduli are pairwise coprime, CRT guarantees a unique solution modulo the product of the moduli.
- The CRT formula constructs the solution using `Nᵢ=N/nᵢ` and inverses `uᵢ` such that `Nᵢuᵢ≡1 (mod nᵢ)`.
- A modular inverse exists if and only if two numbers are coprime; it can be found using the extended Euclidean algorithm.
- For two arbitrary moduli, the system has a solution if and only if the two remainders are congruent modulo the greatest common divisor of the two moduli.
- When a solution exists with non-coprime moduli, it is unique modulo the least common multiple.
- For multiple arbitrary moduli, one can combine pairwise and check compatibility at each step.
- CRT helps reconstruct numbers, combine cycles, and improve efficiency of certain modular arithmetic computations.
