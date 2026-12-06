# Fast exponentiation by the bit-length of the exponent

Fast exponentiation computes \(a^e\) by exploiting the binary representation of the exponent \(e\). Instead of multiplying \(a\) by itself \(e-1\) times, the algorithm squares the result at each bit and multiplies by \(a\) only when the current bit is 1. Since the bit-length of \(e\) is \(k=\lfloor\log_2 e\rfloor+1\), the algorithm requires only \(O(k)=O(\log e)\) arithmetic multiplications.

However, the number of multiplications is not the entire cost when operands are large integers. If computing \(a^e\) exactly, the bit count of the result can be proportional to \(e\), i.e., growing exponentially in the bit-length \(k\) of the exponent. Bit analysis must include operand sizes, large-integer multiplication cost, and result writing cost. For modular exponentiation, the result and intermediate values are kept smaller than the modulus, giving a different bit bound that is often more useful in cryptography.

This lesson belongs to the **Bit Complexity** chapter of the course on analyzing algorithm correctness, time, and memory. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while also covering lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement. After this lesson, the learner can:

- Describe the fast exponentiation algorithm using the binary representation of the exponent.
- Prove correctness via a bit-prefix invariant.
- Count the exact number of squarings and extra multiplications.
- Distinguish arithmetic operation count from bit complexity.
- Analyze the result size \(a^e\) and large-integer multiplication cost.
- Analyze modular exponentiation when operands are bounded by the modulus.
- Recognize limits imposed by output size, memory, and implementation.

## 1. How Many Bits Represent the Exponent?

In this lesson, first consider a non-negative integer \(e\). For \(e\geq1\), the binary representation has the form:

\[
e=(b_{k-1}b_{k-2}\ldots b_1b_0)_2
\]

where \(b_{k-1}=1\) and each bit \(b_i\) belongs to \(\{0,1\}\). The number of bits is:

\[
\boxed{k=\lfloor\log_2 e\rfloor+1}
\]

Examples:

| Exponent \(e\) | Binary | Bit count \(k\) | Number of 1 bits |
|---:|---:|---:|---:|
| 1 | \(1\) | 1 | 1 |
| 5 | \(101\) | 3 | 2 |
| 13 | \(1101\) | 4 | 3 |
| 31 | \(11111\) | 5 | 5 |
| 32 | \(100000\) | 6 | 1 |

Let:

\[
\operatorname{popcount}(e)=\sum_{i=0}^{k-1}b_i
\]

be the number of 1 bits in the binary representation.

For \(e=0\), the binary representation is 0 by standard convention and \(a^0=1\) by the convention of the problem. The algorithm can return immediately without any multiplication.

## 2. Idea of Squaring and Multiplying by Bits

We process the bits of \(e\) from left to right. Suppose we have read a binary prefix with value \(p\), so the temporary result is:

\[
r=a^p
\]

When reading the next bit \(b\in\{0,1\}\), the new prefix value is:

\[
p'=2p+b
\]

Therefore:

\[
a^{p'}=a^{2p+b}=(a^p)^2a^b
\]

We only need to:

1. Square the current result: \(r\leftarrow r^2\).
2. If the new bit equals 1, multiply by the base: \(r\leftarrow r\cdot a\).

Each bit after the first requires one squaring and at most one additional multiplication.

## 3. Fast Exponentiation Pseudocode

The algorithm below computes exact integer powers for \(e\geq0\):

~~~text
FAST-POWER(a, e):
    if e < 0:
        report "negative exponent is not an integer power"
        return ERROR

    if e == 0:
        return 1

    bits = binary representation of e
    result = a

    for bit in bits after the first bit:
        result = result * result

        if bit == 1:
            result = result * a

    return result
~~~

The first bit is always 1, so we initialize result to \(a\) instead of performing a redundant multiplication \(1\cdot a\).

If computing powers with negative exponents over rational numbers is needed, the result is the reciprocal \(1/a^{|e|}\) when \(a\ne0\). If computing modulo \(m\), a negative exponent only makes sense when \(a\) has a modular inverse modulo \(m\), i.e., \(\gcd(a,m)=1\). Those two cases must be handled separately.

## 4. Proving Correctness with an Invariant

We prove the algorithm returns \(a^e\).

**Invariant:** After processing a binary prefix of value \(p\), the variable result equals:

\[
result=a^p
\]

### 4.1. Initialization

The first bit of the binary representation of \(e>0\) is always 1. The initial prefix has value \(p=1\), and the algorithm sets:

\[
result=a=a^1
\]

The invariant holds before processing the remaining bits.

### 4.2. Maintenance

Assume the invariant holds before reading the next bit \(b\). The new prefix value is \(p'=2p+b\).

The algorithm squares:

\[
result^2=(a^p)^2=a^{2p}
\]

If \(b=0\), no further multiplication is needed and \(a^{2p}=a^{p'}\).

If \(b=1\), the algorithm multiplies by \(a\):

\[
result^2a=a^{2p+1}=a^{p'}
\]

Therefore, the invariant continues to hold after every bit.

### 4.3. Termination

After processing all \(k\) bits, the prefix is the entire exponent \(e\). By the invariant:

\[
result=a^e
\]

The algorithm returns the correct result.

## 5. Counting Multiplications

For \(e>0\) with \(k\) bits:

- There are \(k-1\) bits after the first bit, so there are exactly \(k-1\) squarings.
- Each 1 bit after the first bit generates one additional multiplication by \(a\). There are \(\operatorname{popcount}(e)-1\) such multiplications.

Total multiplication count of the pseudocode:

\[
\boxed{
N_{\mathrm{mul}}
=(k-1)+(\operatorname{popcount}(e)-1)
=k+\operatorname{popcount}(e)-2
}
\]

Since:

\[
1\leq\operatorname{popcount}(e)\leq k
\]

we have:

\[
k-1\leq N_{\mathrm{mul}}\leq2k-2
\]

for \(e>0\). Therefore:

\[
\boxed{N_{\mathrm{mul}}=O(k)=O(\log e)}
\]

This is the count of arithmetic multiplications, not bit operations.

## 6. Example: Computing \(a^{13}\)

We have:

\[
13=(1101)_2
\]

Initialize result to \(a\) from the first bit 1. Then process the remaining three bits:

| New bit | Operation | Prefix exponent value | Result |
|---:|---|---:|---|
| Init 1 | Set \(result=a\) | 1 | \(a\) |
| 1 | Square then multiply by \(a\) | 3 | \(a^3\) |
| 0 | Square | 6 | \(a^6\) |
| 1 | Square then multiply by \(a\) | 13 | \(a^{13}\) |

The number of squarings is \(k-1=3\). The number of 1 bits is 3, so there are \(3-1=2\) extra multiplications by \(a\). Total: 5 multiplications.

If multiplying \(a\) by itself sequentially 12 times, we need 12 multiplications. Fast exponentiation reduces the multiplication count from linear in the value \(e\) to linear in the bit count \(k\).

## 7. Analysis in the Arithmetic Operation Model

If treating each integer multiplication as a constant-cost operation, the algorithm has:

\[
T_{\mathrm{arith}}(e)=O(k)=O(\log e)
\]

This model is appropriate when numbers always stay within a fixed-width numeric type and multiplication of that type is considered \(O(1)\).

However, when computing \(a^e\) exactly using large integers, operand lengths grow at each step. Multiplying two 16-bit numbers and multiplying two million-bit numbers do not have the same cost. Then one must switch to the bit model.

## 8. Bit Size of the Exact Result

Suppose \(a\) is an integer with \(|a|\geq2\). The bit-length of \(a\) is:

\[
b=\lfloor\log_2|a|\rfloor+1
\]

The result \(a^e\) has bit-length approximately:

\[
L=\lfloor e\log_2|a|\rfloor+1
\]

Since \(\log_2|a|=\Theta(b)\), we have:

\[
\boxed{L=\Theta(eb)}
\]

This is the size of the result that must be materialized. If \(a=0,1,-1\), the result can have constant size; the formula above is for \(|a|\geq2\).

### 8.1. Example of Output Growing with Exponent Value

Suppose base \(a=2\), then:

\[
2^e
\]

has exactly \(e+1\) bits. If the exponent has \(k\) bits then the value \(e\) can be near \(2^k\), so the result may require nearly \(2^k\) bits.

For example:

\[
e=2^{20}
\]

has a binary representation of 21 bits, yet \(2^e\) has \(e+1=1\,048\,577\) bits.

Therefore, one cannot describe the cost of computing and outputting \(a^e\) as merely \(O(k)\) bit operations. The algorithm uses only \(O(k)\) multiplications, yet the multiplications get larger and the output itself can be huge.

## 9. Cost Model for Large-Integer Multiplication

Let \(M(s)\) be the number of bit operations needed to multiply two integers of at most \(s\) bits. Several choices:

| Method | Cost bound for multiplying two \(s\)-bit numbers |
|---|---|
| Schoolbook multiplication | \(O(s^2)\) |
| Karatsuba | \(O(s^{\log_2 3})\) |
| Faster multiplication algorithms | Near-linear in \(s\), with logarithmic factors |

We do not need to fix a specific multiplication algorithm. Fast exponentiation analysis can be expressed in terms of \(M(s)\), then substituted with the bound of the multiplication used in the system.

Squaring sometimes has a specialized implementation faster than multiplying two distinct operands. If the model has a separate function \(S(s)\) for squaring cost, \(S(s)\) can be used; for simplicity, this lesson uses \(M(s)\) as a general bound.

## 10. Bit Complexity When Computing \(a^e\) Exactly

With the algorithm reading bits from left to right, the prefix exponent grows by the rule:

\[
p'=2p+b_i
\]

Then the temporary result has the form \(a^p\). With \(|a|\geq2\), the length of the temporary result is proportional to \(p\cdot b\). Each squaring loop at least doubles the prefix exponent, so operand sizes grow geometrically across iterations.

If letting \(L\) be the bit count of the final result, a safe bound is:

\[
\boxed{T_{\mathrm{bit}}=O(k\,M(L))}
\]

because there are \(O(k)\) multiplications and each multiplication processes operands of at most \(L\) bits.

For standard regular multiplication cost functions, where the sum of multiplication costs over geometrically increasing sizes is bounded by a constant times the cost at the final size, we have the tighter bound:

\[
\boxed{T_{\mathrm{bit}}=O(M(L))}
\]

The idea is that intermediate sizes nearly double. The sum:

\[
M(L_1)+M(L_2)+\cdots+M(L_{k-1})
\]

is dominated by the last term when \(M(s)\) grows sufficiently regularly in \(s\). With schoolbook multiplication, the sum of squares of geometric sizes is a geometric series and has order \(O(L^2)\), not \(O(kL^2)\).

Besides computation cost, merely writing \(L\) output bits already requires:

\[
\boxed{\Omega(L)}
\]

bit operations or character output operations in the corresponding model. Therefore, when computing exact powers, large output is an unavoidable limit that cannot be eliminated by optimizing the multiplication count.

### 10.1. Bound with Schoolbook Multiplication

If:

\[
M(L)=O(L^2)
\]

then by the geometric growth property of intermediates:

\[
T_{\mathrm{bit}}=O(L^2)
\]

by the geometric sum bound. Adding the cost of reading the exponent and writing the result, the bound remains dominated by \(O(L^2)\) when \(L\) is large enough.

### 10.2. Memory

To store the exact result, \(\Theta(L)\) bits are required. Large-integer multiplications typically need temporary storage of the same order as operand size. Thus working memory can be \(O(L)\) bits with an implementation that reuses buffers properly; a library may need additional temporary memory depending on the multiplication algorithm.

## 11. Why O(log e) Multiplications Does Not Imply Polynomial Time in the Input?

The input of the computation consists of representations of base \(a\) and exponent \(e\). If the exponent has \(k\) bits then:

\[
e<2^k
\]

However, the exact result can need:

\[
L=\Theta(eb)=\Theta(2^k b)
\]

bits when the exponent is near the maximum of the \(k\)-bit range.

An algorithm cannot write an \(L\)-bit output in less than \(\Omega(L)\) time. Therefore, even though the algorithm uses \(O(k)\) arithmetic multiplications, it cannot compute and output the exact result in time polynomial in \(k\) if \(L\) grows exponentially in \(k\).

This is not a flaw of fast exponentiation. It is the mandatory cost of representing the result. If the problem only needs a remainder modulo something, constructing a giant integer can be avoided.

## 12. Fast Modular Exponentiation

Given integer \(a\), exponent \(e\geq0\), and modulus \(m>1\). We need to compute:

\[
a^e\bmod m
\]

After each multiplication, take the remainder modulo \(m\). Since the remainder always lies in the range:

\[
0\leq r<m
\]

each intermediate value needs at most:

\[
q=\lceil\log_2 m\rceil
\]

bits.

Pseudocode:

~~~text
MODULAR-POWER(a, e, m):
    require m > 1 and e >= 0

    if e == 0:
        return 1 mod m

    bits = binary representation of e
    a = a mod m
    result = a

    for bit in bits after the first bit:
        result = (result * result) mod m

        if bit == 1:
            result = (result * a) mod m

    return result
~~~

This has the same squaring-and-multiplying structure. Taking modulo after each multiplication keeps intermediate sizes bounded by the bit count of \(m\).

## 13. Correctness Proof of Modular Exponentiation

We use the invariant:

\[
result\equiv a^p\pmod m
\]

where \(p\) is the value of the processed bit prefix.

Initially \(p=1\), and:

\[
result=a\bmod m
\]

so the invariant holds.

When reading the next bit \(b\), the new prefix is \(p'=2p+b\). Modular squaring:

\[
result^2\equiv a^{2p}\pmod m
\]

If \(b=1\), multiply by \(a\):

\[
result^2a\equiv a^{2p+1}\pmod m
\]

If \(b=0\), only squaring is needed. The invariant is maintained.

After the last bit, \(p=e\), so:

\[
result\equiv a^e\pmod m
\]

The algorithm returns the correct remainder.

## 14. Bit Complexity of Modular Exponentiation

Let:

- \(k\): number of bits of exponent \(e\).
- \(q=\lceil\log_2m\rceil\): number of bits of modulus.
- \(b_a\): number of bits of input base \(a\).
- \(M(q)\): cost of multiplying two numbers of at most \(q\) bits.
- \(D(q)\): cost of reducing a product of at most \(2q\) bits modulo a \(q\)-bit modulus.
- \(R(b_a,q)\): cost of reducing input base modulo \(m\).

Each loop processing one bit performs at most two modular multiplications. There are \(k-1\) iterations, so the number of modular multiplications is \(O(k)\).

Each modular multiplication consists of multiplying two \(q\)-bit numbers and reducing by \(m\). Therefore:

\[
\boxed{
T_{\mathrm{mod}}(k,q)
=O(R(b_a,q)+k(M(q)+D(q)))
}
\]

If the input base is already normalized between 0 and \(m-1\), the \(R(b_a,q)\) term can be omitted. With standard big-integer implementations having division or reduction in \(O(M(q))\), we have:

\[
\boxed{T_{\mathrm{mod}}(k,q)=O(R(b_a,q)+kM(q))}
\]

If using schoolbook multiplication and basic long division:

\[
M(q)=O(q^2),\qquad D(q)=O(q^2)
\]

so:

\[
\boxed{T_{\mathrm{mod}}(k,q)=O(R(b_a,q)+kq^2)}
\]

Auxiliary memory is \(O(q)\) bits for intermediate values and arithmetic buffers, besides input storage.

Unlike exact exponentiation, the modular result has only \(q\) bits, not growing with the exponent value. Therefore, the algorithm runs in polynomial time in \(k\) and \(q\) in the bit model.

## 15. Example: Computing \(7^{13}\bmod 11\)

We have:

\[
13=(1101)_2
\]

Initialize:

\[
result=7
\]

Process the remaining bits:

| Bit | Operation | Value modulo 11 |
|---:|---|---:|
| Init 1 | \(7\) | 7 |
| 1 | \(7^2\cdot7\bmod11\) | \(49\cdot7\bmod11=2\) |
| 0 | \(2^2\bmod11\) | 4 |
| 1 | \(4^2\cdot7\bmod11\) | \(16\cdot7\bmod11=2\) |

Thus:

\[
\boxed{7^{13}\bmod11=2}
\]

At every step, intermediate results are smaller than 11 and need only 4 bits to represent.

## 16. Comparing Exact Exponentiation and Modular Exponentiation

| Property | Exact computation \(a^e\) | Computing \(a^e\bmod m\) |
|---|---|---|
| Bit-processing iterations | \(O(k)\) | \(O(k)\) |
| Intermediate size | Grows to \(L=\Theta(eb)\) for \(|a|\geq2\) | Bounded by \(q=O(\log m)\) bits |
| Arithmetic multiplications | \(O(k)\) | \(O(k)\) modular multiplications |
| Typical bit complexity | \(O(M(L))\) with regular multiplication cost | \(O(kM(q))\) when reduction costs \(O(M(q))\) |
| Output size | Can be huge | At most \(q\) bits |
| Main memory | \(O(L)\) bits | \(O(q)\) bits |

The two problems use the same idea yet have different intermediate sizes. This is why bit analysis cannot merely count loop iterations or multiplications.

## 17. Special Cases and Input Validation

A complete implementation should define clearly:

- \(e=0\): return 1, or \(1\bmod m\) in the modular problem.
- \(e=1\): return \(a\), or \(a\bmod m\).
- \(a=0\): for \(e>0\), the result is 0; handle separately if the problem allows \(0^0\).
- \(a=1\): the result is always 1.
- \(a=-1\): the result depends on the parity of \(e\).
- \(e<0\): not an ordinary integer power; in modular arithmetic check whether the inverse exists.
- \(m\leq1\): not a valid modulus under the current convention.

If the base is negative and the exponent is a non-negative integer, squaring and multiplying remains correct. The sign of the result is determined by the parity of the exponent.

## 18. Applications in Cryptography

Modular exponentiation is a fundamental operation in many public-key cryptosystems. A computation has the form:

\[
c=m^e\bmod N
\]

or:

\[
m=c^d\bmod N
\]

In RSA, exponents and moduli can have hundreds or thousands of bits. Fast exponentiation makes the number of modular multiplications proportional to the bit count of the exponent rather than its value.

However, ordinary timing analysis is not enough to evaluate cryptographic security. If conditional branching on 1 bits makes running time depend on bits of a secret exponent, timing can leak information via a timing side channel.

Cryptographic implementations typically use constant-time algorithms or bit-processing methods designed to reduce secret-data dependence. Avoid writing modular exponentiation for secret keys yourself when cryptographic libraries already provide audited implementations.

## 19. Implementation and Performance Measurement

When implementing fast exponentiation, state clearly:

- Fixed-width numeric type or arbitrary-precision big integers.
- Whether overflow occurs; if so, whether it is detected or ignored.
- Whether multiplication uses schoolbook, Karatsuba, or another algorithm.
- What cost modulo or division has.
- Bit counts of base, exponent, and modulus.
- Exact result size if not using modulo.
- Peak memory and bytes allocated.

For empirical measurement, independently vary:

1. Number of bits \(k\) of the exponent.
2. Number of bits \(b\) of the base.
3. Number of bits \(q\) of the modulus.
4. Density of 1 bits in the exponent.
5. Multiplication type and big-integer library configuration.

With exact exponentiation, measuring time in \(k\) alone can be misleading because result size also depends on the exponent value. With modular exponentiation, track both \(k\) and \(q\), because \(k\) determines the iteration count while \(q\) determines the cost of each modular multiplication.

## 20. Common Mistakes

- **Calling \(O(\log e)\) the complete bit complexity.** That is only the count of arithmetic multiplications; operand sizes can grow with \(e\).
- **Using exponent value instead of bit count.** If \(e\) has \(k\) bits then \(e\) can be near \(2^k\).
- **Forgetting to account for output size.** With \(|a|\geq2\), \(a^e\) can need \(\Theta(eb)\) bits.
- **Assuming fast exponentiation always runs in polynomial time in input bit count.** If the full exact result must be output, the output can be exponential in \(k\).
- **Not reducing modulo after each multiplication.** Intermediates can grow huge and defeat the benefit of modular exponentiation.
- **Counting each large-integer multiplication as \(O(1)\).** Cost depends on operand bit-lengths.
- **Miscounting multiplications.** With initialization from the first bit, the multiplication count is \(k+\operatorname{popcount}(e)-2\) for \(e>0\).
- **Ignoring exponents equal to 0 or negative.** These cases need separate conventions and handling.
- **Confusing modular multiplications with unbounded integer multiplications.** The modulus keeps intermediate sizes at \(O(q)\) bits.
- **Ignoring timing leaks in cryptography.** Branches depending on secret bits can create side channels.

## 21. Practice Exercises

**Exercise 1.** How many bits and how many 1 bits does the exponent \(e=45\) have? Under the algorithm in this lesson, how many squarings and how many extra multiplications are needed?

**Answer hint:**

\[
45=(101101)_2
\]

Thus \(k=6\), \(\operatorname{popcount}(45)=4\). Number of squarings is \(k-1=5\); number of extra multiplications is \(4-1=3\). Total: 8 multiplications.

**Exercise 2.** Base \(a\) has 12 bits, \(|a|\geq2\), and exponent \(e=1\,000\). Estimate the order of the bit count of the exact result \(a^e\).

**Answer hint:** With \(b=12\), result length \(L=\Theta(eb)=\Theta(12\,000)\) bits. A closer value is \(\lfloor e\log_2|a|\rfloor+1\).

**Exercise 3.** Modulus \(m\) has \(q=2\,048\) bits, exponent has \(k=3\,072\) bits. If using schoolbook multiplication and long division, what is the bit-complexity bound of modular exponentiation?

**Answer hint:**

\[
O(kq^2)=O(3\,072\cdot2\,048^2)
\]

bit operations, omitting constants and initialization cost. The general bound is \(O(k(M(q)+D(q)))\).

**Exercise 4.** Why can an algorithm using \(O(k)\) multiplications still take exponential time in \(k\) when computing \(a^e\) exactly?

**Answer hint:** The exponent \(e\) can be near \(2^k\). With \(|a|\geq2\), the result has \(\Theta(eb)\) bits, which can be \(\Theta(2^k b)\). Merely outputting the result already requires time at least proportional to the output bit count.

## Conclusion

Fast exponentiation processes the binary representation of the exponent, using \(k-1\) squarings and \(\operatorname{popcount}(e)-1\) extra multiplications, so it needs \(O(k)\) arithmetic multiplications. When computing \(a^e\) exactly, result size can be \(\Theta(eb)\) bits and multiplication cost must be analyzed by operand length; one cannot equate \(O(\log e)\) multiplications with \(O(\log e)\) bit operations. When computing modulo \(m\), reducing after each multiplication keeps intermediates at \(O(\log m)\) bits, giving a typical bound of \(O(kM(\log m))\). Proper analysis must state whether exact result or remainder is computed, the integer multiplication model, input sizes, output size, and memory.
