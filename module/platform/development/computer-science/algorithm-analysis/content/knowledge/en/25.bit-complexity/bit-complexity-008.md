# Modular arithmetic and intermediate value sizes

The modulo operation appears in divisibility testing, key hashing, congruence arithmetic, the Euclidean algorithm, modular exponentiation, and cryptography. In the simple RAM model, we often treat remainder division as a constant-cost operation. This assumption holds when numbers fit within a fixed-width machine word. With arbitrary-length integers, the cost must be measured by the bit-length of the operands.

A multiplication can produce a product nearly twice as long as the operands. Remainder division can receive a very long dividend even though the remainder result is short. Therefore, for accurate analysis, we must track both input sizes and intermediate value sizes before reduction.

For an integer \(x\), the binary representation length is denoted:

\[
\ell(x)=
\begin{cases}
1,&x=0,\\
\lfloor\log_2|x|\rfloor+1,&x\ne0.
\end{cases}
\]

If \(a\) has \(n\) bits and a positive modulus \(m\) has \(b\) bits, Euclidean division uniquely determines two integers \(q,r\) such that:

\[
a=qm+r,\qquad 0\le r<m.
\]

The remainder \(r=a\bmod m\) has at most \(b\) bits, yet the computation may have to process an \(n\)-bit dividend and quotient \(q\). If multiplying two remainders smaller than \(m\), the intermediate product can require up to \(2b\) bits before taking modulo again.

This lesson belongs to **Computer Science Algorithm Analysis**, which studies algorithm correctness, time, and memory by encoding size and cost models. We will define modulo via Euclidean division, analyze quotient and remainder sizes, derive cost bounds for remainder division, track intermediate values in modular addition, multiplication, and exponentiation, and address overflow issues in fixed-width integers.

After this lesson, you can:

- Define the modulo operation using Euclidean division and state the non-zero modulus condition.
- Distinguish numerical value from the number of bits needed to encode that value.
- Estimate the sizes of quotient, remainder, sum, and product.
- Analyze remainder cost by the bit-lengths of dividend and divisor.
- Explain why the remainder operator is not automatically \(O(1)\) in the bit model.
- Reduce operands before multiplication to control intermediate sizes.
- Analyze modular addition, subtraction, multiplication, and exponentiation.
- Use binary exponentiation to compute \(a^e\bmod m\) with a multiplication count proportional to the bit count of \(e\).
- Recognize overflow risks even when the final modular result is small.
- Choose safe numeric types or modular multiplication methods.
- Track the role of the Euclidean algorithm and modular inverses.
- Express complexity in terms of the bit counts of inputs and intermediate values.

## 1. Bit Complexity Model

In the simple RAM model, many arithmetic operations are assumed to have constant cost. This assumption is convenient when all values fit within a fixed-width machine word. If inputs contain arbitrary large integers, addition, multiplication, division, and modulo must process a number of bits varying with the input.

The bit complexity model measures cost by the number of bits read, written, and processed.

### Binary Length

For a non-negative integer \(x\):

\[
\ell(x)=
\begin{cases}
1,&x=0,\\
\lfloor\log_2x\rfloor+1,&x>0.
\end{cases}
\]

Examples:

| Value | Binary representation | Number of bits |
|---:|---|---:|
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |
| 255 | 11111111 | 8 |

A number of value around \(2^b\) needs about \(b+1\) bits. Bit count grows logarithmically with numerical value.

### Decimal Input and Binary Input

If a positive number has \(d\) decimal digits, its binary length is approximately:

\[
\ell(x)\approx d\log_2 10\approx3.322d.
\]

Both representations have lengths linearly proportional to each other, so polynomial orders are typically preserved when converting between decimal and binary representations. However, conversion still has cost and must be included if it lies on the measured execution path.

### Why Do Intermediate Values Matter?

A program may receive two \(n\)-bit numbers yet produce a product nearly \(2n\) bits long. Exponentiation can create a number whose bit count grows very rapidly without reduction. If analysis relies only on input length while ignoring intermediate numbers, we may underestimate time and memory.

## 2. Modulo via Euclidean Division

Given an integer \(a\) and a positive modulus \(m>0\). Euclidean division gives two unique integers \(q,r\) satisfying:

\[
\boxed{a=qm+r,\qquad 0\le r<m.}
\]

The number \(r\) is called the Euclidean remainder of \(a\) when divided by \(m\), written \(r=a\bmod m\). Modulo with modulus \(0\) is undefined.

### Positive Number Example

With \(a=29\), \(m=6\):

\[
29=4\cdot6+5
\]

so \(29\bmod6=5\).

### Negative Number Example

With \(a=-29\), \(m=6\), the Euclidean remainder must lie in the interval \(0\le r<6\):

\[
-29=(-5)\cdot6+1.
\]

Therefore, under the Euclidean convention:

\[
-29\bmod6=1.
\]

Some programming languages define a signed remainder operator matching the sign of the dividend, so computing the remainder of \(-29\) divided by \(6\) may return \(-5\) instead of \(1\). One must distinguish mathematical semantics from the operator semantics of the language in use.

### Normalizing Negative Remainders

If the language returns a possibly negative remainder \(r\), for \(m>0\), it can be normalized:

~~~text
EUCLIDEAN-MOD(a, m):
    require m > 0
    r = remainder(a, m)
    if r < 0:
        r = r + m
    return r
~~~

Since signed division remainder has magnitude less than \(m\), if \(r<0\) then \(r+m\) lies in the range \(0\) to \(m-1\). In fixed numeric types, one must still verify the semantics and representation limits of the specific operation.

## 3. Bit Counts of Quotient and Remainder

Suppose \(a\ge0\) has \(n\) bits, \(m>0\) has \(b\) bits, and \(n\ge b\). From the division:

\[
a=qm+r,\qquad0\le r<m.
\]

We have the following bounds.

### Remainder

Since \(r<m\), the bit count of the remainder does not exceed the bit count of the modulus:

\[
\boxed{\ell(r)\le b.}
\]

If \(m\) has \(b\) bits then \(m<2^b\), hence \(r<m<2^b\).

### Quotient

For \(a\ge0\), the quotient is \(q=\lfloor a/m\rfloor\). When \(a\) has \(n\) bits and \(m\) has \(b\) bits, the quotient needs at most about \(n-b+1\) bits if non-zero. If \(a<m\), the quotient equals \(0\), and the remainder is \(a\) itself.

### Example

Suppose \(a\) has 1000 bits and \(m\) has 100 bits. After division:

- The quotient has at most about 901 bits.
- The remainder has at most 100 bits.
- Computing the remainder still must read and process the 1000-bit dividend.

A short remainder does not mean the computation producing it is always cheap. Cost also depends on the lengths of the operands before reduction.

## 4. Size of Sums and Differences

Given two non-negative integers \(x,y\), having \(u\) and \(v\) bits respectively.

### Addition

We have:

\[
x+y<2^{\max(u,v)+1}.
\]

Therefore:

\[
\boxed{\ell(x+y)\le\max(u,v)+1.}
\]

Binary addition processes from right to left and propagates carries. With standard representation, the cost is \(O(\max(u,v))\) bit operations.

### Subtraction

If \(x\ge y\), the result \(x-y\) is no larger than \(x\), so it does not require more bits than the largest operand. If negative results are allowed, a sign representation convention is needed; length remains \(O(\max(u,v))\).

### Adding Multiple Numbers

If adding \(t\) numbers, each having at most \(b\) bits and all non-negative, the sum can need up to:

\[
b+\lceil\log_2t\rceil
\]

bits, since the sum does not exceed \(t(2^b-1)\). This matters in algorithms accumulating many products or weights: the accumulator can become longer than individual terms.

## 5. Size of Products

Given two integers \(x,y\) having \(u\) and \(v\) bits respectively. Then:

\[
x<2^u,\qquad y<2^v.
\]

Hence:

\[
xy<2^{u+v}.
\]

Therefore:

\[
\boxed{\ell(xy)\le u+v.}
\]

If both operands have \(b\) bits, the product can need nearly \(2b\) bits.

### Example

Two 64-bit numbers can have a product needing up to 128 bits. If keeping the result in a single 64-bit variable, the high part can be lost or multiplication can overflow depending on the language and data type.

### Classical Multiplication

Multiplying two binary numbers by the schoolbook method can be done by multiplying each bit of one number with the other and adding shifted results. With two \(b\)-bit operands, the bit operation count is on the order of:

\[
O(b^2).
\]

Fast multiplication algorithms improve this bound when numbers are very large. Let \(M(b)\) be the cost of multiplying two numbers of about \(b\) bits; large-number arithmetic algorithms can then be expressed in terms of \(M(b)\) instead of fixing \(b^2\).

### Do Not Assume the Product Still Has b Bits

If a program computes \((a\cdot b)\bmod m\), the product \(a\cdot b\) is formed before taking modulo in the mathematical expression. If \(a,b<m\) and \(m\) has \(k\) bits, the product can require nearly \(2k\) bits. A numeric type wide enough for only \(k\) bits will not guarantee correct multiplication.

## 6. Intermediate Size in Modular Expressions

Consider the expression:

\[
(a\cdot b+c)\bmod m.
\]

Suppose \(a,b,c\) all have at most \(n\) bits.

- The product \(a\cdot b\) can need \(2n\) bits.
- The sum \(a\cdot b+c\) can need one extra bit beyond the largest operand.
- Only after performing remainder division is the result bounded below \(m\).

Thus the final result can be very small while intermediate values are very large.

### Reducing Operands Before Multiplication

For \(m>0\), congruence properties allow:

\[
(a\cdot b)\bmod m
=
((a\bmod m)(b\bmod m))\bmod m.
\]

Let \(a'=a\bmod m\), \(b'=b\bmod m\). We have:

\[
0\le a',b'<m
\]

and therefore:

\[
a'b'<m^2.
\]

If \(m\) has \(k\) bits, the product after reduction needs at most about \(2k\) bits, regardless of how many bits \(a,b\) originally had.

### Benefits and Limits

Reducing before multiplying caps the intermediate product size by the modulus. However, the two computations \(a\bmod m\) and \(b\bmod m\) still must be performed if the initial operands are not yet in the canonical range. If \(a,b\) are very long while \(m\) is short, the cost of those two input remainder divisions still must be counted.

## 7. Congruence Properties and Modulo

For \(m>0\), two integers \(a,b\) are congruent modulo \(m\) if:

\[
a\equiv b\pmod m,
\]

meaning \(m\) divides the difference \(a-b\).

If \(a\equiv b\pmod m\) and \(c\equiv d\pmod m\), then:

\[
a+c\equiv b+d\pmod m,
\]
\[
a-c\equiv b-d\pmod m,
\]
\[
ac\equiv bd\pmod m.
\]

Therefore, one can replace an operand with an equivalent remainder without changing the final modular result.

### Modular Addition and Multiplication

\[
(a+b)\bmod m
=
((a\bmod m)+(b\bmod m))\bmod m,
\]

\[
(ab)\bmod m
=
((a\bmod m)(b\bmod m))\bmod m.
\]

For a non-negative integer exponent \(e\):

\[
a^e\bmod m
=
((a\bmod m)^e)\bmod m.
\]

One can reduce after every intermediate multiplication to keep remainders always smaller than the modulus.

### No Arbitrary Division in Congruences

From \(ac\equiv bc\pmod m\) one cannot always divide both sides by \(c\). Canceling \(c\) is valid only when \(c\) is invertible modulo \(m\), equivalent to:

\[
\gcd(c,m)=1.
\]

This is why modular inverses require the coprimality condition.

## 8. Cost of Division and Remainder in the Bit Model

Modulo is typically computed using an integer division algorithm, even when only the remainder is needed rather than the quotient.

Suppose the dividend has \(n\) bits and the positive divisor has \(b\) bits, with \(n\ge b\).

### Schoolbook Binary Division

One can process each bit of the dividend from left to right:

1. Shift the current remainder left by one bit.
2. Bring the next bit into the remainder.
3. Compare with the divisor.
4. If the remainder is at least the divisor, subtract the divisor and record the corresponding quotient bit.

During this process, the temporary remainder needs at most about \(b+1\) bits. Each step may require comparing and subtracting \(O(b)\) bits. There are \(n\) input bits, so a simple bound is:

\[
\boxed{O(nb)}
\]

bit operations for division/remainder via the schoolbook algorithm. When \(n\) and \(b\) are both of order \(N\), the bound becomes \(O(N^2)\).

This is the bound for basic binary division. Fast division algorithms can improve it when numbers are very large.

### Small Modulus and Single-Word Divisor

If \(m\) has far fewer bits than \(a\), remainder cost can be lower than dividing two numbers of equal length. The \(O(nb)\) bound reflects this: the dividend is \(n\) bits long, while each step processes a remainder sized by \(b\).

If \(m\) fits within one machine word, one can scan the words of \(a\) and maintain the remainder step by step. With fixed word width, cost is typically linear in the number of words of \(a\), i.e., linear in the bit count of \(a\) if word width is treated as constant.

### Fast Division Algorithms

For two numbers of size around \(N\) bits, fast division algorithms can achieve bounds related to multiplication cost \(M(N)\), often expressed as \(O(M(N))\) or an equivalent bound depending on the algorithm and assumptions. In specific analyses, the assumed arithmetic algorithm must be stated.

## 9. Why Is the Remainder Operator Not Always O(1)?

In programming languages, remainder is often written concisely as a single operator. On a CPU, fixed-width integer division may be executed by one instruction or a hardware instruction sequence. Yet the operand width of a machine type is finite.

If an algorithm uses arbitrary large integers, operand lengths grow with the input. Then the remainder operation has cost depending on bit count.

| Model | Assumption | View of modulo |
|---|---|---|
| Fixed-word RAM | Integers fit in machine words, word division is primitive | Can be viewed as \(O(1)\) |
| Bit complexity | Integers have arbitrary length | Cost depends on operand length |

An \(O(1)\) conclusion for remainder holds only in a model with fixed machine-word width and assuming constant-cost hardware division.

If \(a\) has one million bits and \(m\) has half a million bits, taking the remainder cannot be faithfully modeled as a constant-time operation in the bit model. The algorithm must process very large data.

Instead of writing "every modulo is \(O(1)\)" unconditionally, state the dividend bit-length, modulus bit-length, assumed division algorithm, numeric type in use, and cost model.

## 10. Safe Modular Addition and Subtraction

Suppose \(m>0\), and two canonical remainders:

\[
0\le x,y<m.
\]

### Modular Addition

We need to compute \(z=(x+y)\bmod m\). Since \(0\le x+y<2m\), \(m\) needs to be subtracted at most once:

\[
z=
\begin{cases}
x+y-m,&x+y\ge m,\\
x+y,&x+y<m.
\end{cases}
\]

The temporary sum can require \(b+1\) bits if \(m\) has \(b\) bits.

In fixed numeric types, computing \(x+y\) can overflow before checking the condition. An equivalent form can be used:

~~~text
ADD-MOD(x, y, m):
    require 0 <= x < m
    require 0 <= y < m
    require m > 0

    if x >= m - y:
        return x - (m - y)
    else:
        return x + y
~~~

In the second branch, the condition guarantees \(x+y<m\). In the first branch, we compute \(x+y-m\) as \(x-(m-y)\), avoiding forming a large sum that could overflow.

### Modular Subtraction

We need to compute \(z=(x-y)\bmod m\). If \(x\ge y\), the result is \(x-y\). If \(x<y\), add \(m\):

\[
z=
\begin{cases}
x-y,&x\ge y,\\
x-y+m,&x<y.
\end{cases}
\]

The result always lies in \([0,m-1]\).

### Bit Cost

Adding, subtracting, and comparing \(b\)-bit numbers take \(O(b)\) bit operations under standard algorithms. In fixed numeric types fitting in one machine word, they can be \(O(1)\) in the RAM model.

## 11. Modular Multiplication and Product Size

Suppose \(0\le x,y<m\), and modulus \(m\) has \(b\) bits. We want to compute:

\[
z=(xy)\bmod m.
\]

Since \(x,y<m\), we have \(xy<m^2\). Thus the product needs at most about \(2b\) bits. After taking remainder, \(z<m\) so only \(b\) bits are needed.

### Classical Cost Analysis

- Multiply two \(b\)-bit numbers: \(O(b^2)\) bit operations via schoolbook multiplication.
- Divide an at most \(2b\)-bit product by a \(b\)-bit modulus: \(O(b^2)\) by the schoolbook division bound.
- Result: \(O(b^2)\) for one modular multiplication in the classical model.

More generally, one can write:

\[
T_{\mathrm{mulmod}}(b)=O(M(b)+D(2b,b)),
\]

where \(M(b)\) is multiplication cost and \(D(2b,b)\) is remainder-division cost for an at most \(2b\)-bit dividend and a \(b\)-bit divisor.

### Why Reduce After Every Multiplication?

If multiplying consecutively without taking remainders, the product's bit count grows rapidly. The product of \(t\) \(b\)-bit numbers can need up to \(tb\) bits. Reducing modulo after each step keeps subsequent operands below \(m\), thereby bounding intermediate sizes.

From congruence properties:

\[
xy\bmod m
=
((x\bmod m)(y\bmod m))\bmod m.
\]

We can normalize both operands before multiplying. If they are already canonical remainders, no re-reduction is needed before multiplication.

## 12. Modular Exponentiation by Squaring and Multiplying

Given integer \(a\), exponent \(e\ge0\), modulus \(m>0\). We need to compute \(a^e\bmod m\).

Computing \(a^e\) directly before taking modulo can create a number of roughly \(e\ell(a)\) bits, which is huge. Instead, use binary exponentiation and reduce after each multiplication.

### Idea

Write the exponent in binary:

\[
e=\sum_{i=0}^{L-1}e_i2^i,\qquad e_i\in\{0,1\},
\]

where \(L=\ell(e)\). Then:

\[
a^e=\prod_{i:e_i=1}a^{2^i}.
\]

Powers \(a^{2^i}\) are formed by repeated squaring, each time taking modulo \(m\).

### Pseudocode

~~~text
MOD-POW(a, e, m):
    require e >= 0
    require m > 0

    result = 1 mod m
    base = EUCLIDEAN-MOD(a, m)

    while e > 0:
        if e is odd:
            result = (result * base) mod m

        base = (base * base) mod m
        e = floor(e / 2)

    return result
~~~

The pseudocode describes exact arithmetic operations. When implementing with fixed numeric types, the multiplication in the two update lines must use a sufficiently wide type or a safe modular multiplication routine; taking remainder only after an overflowed multiplication produces the wrong result.

### Correctness

At each loop iteration, base represents \(a^{2^i}\bmod m\) at the current bit position, while result is the modular product of the powers corresponding to processed bits equal to \(1\).

If the lowest bit of \(e\) is \(1\), multiply result by base. Then square base to advance from \(a^{2^i}\) to \(a^{2^{i+1}}\), and shift the exponent right by one bit. When \(e=0\), all bits have been processed and result equals \(a^e\bmod m\).

### Multiplication Count and Bit Complexity

Each iteration processes one bit of the exponent. There are \(L=\ell(e)\) iterations, with at most two modular multiplications per iteration. Thus the number of modular multiplications is \(O(L)=O(\log(e+1))\).

If the modulus has \(b\) bits and one modular multiplication costs \(D_{\mathrm{mod}}(b)\), then:

\[
\boxed{T_{\mathrm{modpow}}=O(\ell(e)D_{\mathrm{mod}}(b))}
\]

plus the initial normalization cost of \(a\).

With schoolbook multiplication and division, \(D_{\mathrm{mod}}(b)=O(b^2)\), so:

\[
T_{\mathrm{modpow}}=O(\ell(e)b^2).
\]

After each update, result and base are normalized to numbers smaller than \(m\), so each has at most \(b\) bits. However, before the modulo step, the product of two such numbers can require nearly \(2b\) bits.

## 13. Example of Computing Modular Exponentiation

Compute:

\[
3^{13}\bmod17.
\]

We use squaring and multiplying:

- \(3^1\bmod17=3\).
- \(3^2\bmod17=9\).
- \(3^4\bmod17=9^2\bmod17=81\bmod17=13\).
- \(3^8\bmod17=13^2\bmod17=169\bmod17=16\).

Since \(13=8+4+1\), we have:

\[
3^{13}\bmod17=(3^8\cdot3^4\cdot3)\bmod17.
\]

Compute sequentially:

\[
16\cdot13=208,\qquad208\bmod17=4,
\]

\[
4\cdot3=12,\qquad12\bmod17=12.
\]

Thus:

\[
\boxed{3^{13}\bmod17=12.}
\]

The value \(3^{13}=1\,594\,323\) is still small enough to compute directly in the example. Yet if the exponent has millions of bits, the power's bit count grows with the exponent's value, making direct computation impractical. Binary exponentiation needs only a multiplication count proportional to the bit count of \(e\), while keeping remainders below the modulus.

## 14. Computing Modulo of a Sum of Products

A common form is:

\[
S=\left(\sum_{i=1}^{t}a_ib_i\right)\bmod m.
\]

If computing the entire sum first before taking remainder, the sum can become huge. We can reduce each product and each addition:

\[
S_0=0,
\]

\[
S_i=(S_{i-1}+(a_i\bmod m)(b_i\bmod m))\bmod m.
\]

Each remainder after normalization is smaller than \(m\). Intermediate products are smaller than \(m^2\), i.e., at most about \(2b\) bits if \(m\) has \(b\) bits.

### Pseudocode

~~~text
MODULAR-DOT-PRODUCT(A, B, m):
    require length(A) == length(B)
    require m > 0

    total = 0

    for i = 0 to length(A) - 1:
        x = EUCLIDEAN-MOD(A[i], m)
        y = EUCLIDEAN-MOD(B[i], m)
        product = (x * y) mod m
        total = (total + product) mod m

    return total
~~~

Let \(t\) be the number of element pairs and \(b=\ell(m)\). If elements are already \(b\)-bit remainders, each iteration needs one modular multiplication and one modular addition. With schoolbook operations, total cost is \(O(tb^2)\).

If input elements have at most \(N\) bits and \(N\ge b\), one must add the cost of reducing each input element. With schoolbook binary division, total cost has bound \(O(tNb+tb^2)\). If \(N<b\) and elements are non-negative, each element is already smaller than the \(b\)-bit modulus so no input remainder step is needed.

Applications include modular dot products, modular matrix multiplication, arithmetic checksums, cryptographic computation steps, and dynamic programming with modulo. In all cases, specify reduction points and the numeric type used to store temporary products.

## 15. Euclidean Algorithm and Modular Inverse

The Euclidean algorithm computes the greatest common divisor using remainder division:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

Repeat until the remainder equals \(0\). Modulo is the central operation, so operand bit-lengths must be tracked.

### Pseudocode

~~~text
GCD(a, b):
    a = abs(a)
    b = abs(b)

    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

### Why Does the Algorithm Terminate?

In each iteration, the new \(b\) satisfies \(0\le a\bmod b<b\). Therefore, the second number strictly decreases while non-zero. A sequence of non-negative integers cannot strictly decrease forever, so the algorithm finishes.

### Iteration Count and Bit Cost

Two consecutive numbers in the Fibonacci sequence produce a high-step case for the Euclidean algorithm. Because Fibonacci numbers grow exponentially in index, iteration count is bounded by \(O(b)\) when inputs have at most \(b\) bits.

This is the iteration count, not total bit cost. Each remainder division has cost depending on operand sizes. When a tight bit bound is needed, sum the costs of divisions across the shrinking operand sequence rather than multiplying iteration count by an unexplained constant cost.

### Modular Inverse

A number \(a\) has a modular inverse modulo \(m\) if there exists \(x\) such that:

\[
ax\equiv1\pmod m.
\]

The necessary and sufficient condition is:

\[
\boxed{\gcd(a,m)=1.}
\]

The extended Euclidean algorithm finds integers \(x,y\) satisfying:

\[
ax+my=\gcd(a,m).
\]

If \(\gcd(a,m)=1\), taking modulo \(m\) yields \(ax\equiv1\pmod m\). Hence \(x\bmod m\) is the modular inverse of \(a\).

Do not divide both sides of a congruence by an arbitrary number unless that number is invertible modulo \(m\).

## 16. Overflow in Modular Multiplication

A common mistake is thinking that because the final result is smaller than \(m\), the multiplication before modulo is also safe.

Consider:

\[
z=(x\cdot y)\bmod m.
\]

Even when \(0\le x,y<m\), the product can be close to \(m^2\). If \(m\) has 64 bits, the product can require up to 128 bits. A numeric type holding only 64 bits cannot represent the product accurately.

### Overflow Happens Before Modulo

Calculations in a program usually execute in order:

1. Multiply both operands in their data type.
2. Obtain the product or an overflowed value.
3. Take the remainder of the current value.

If step 1 already overflowed, modulo in step 3 cannot recover lost bits.

### Remedies

- Use a wider type if it can hold the maximum product.
- Use arbitrary-length integers (big integers).
- Use a safe modular multiplication algorithm that does not form an out-of-bounds product.
- Use fast reduction techniques like Barrett or Montgomery when the model and conditions fit.

Do not assume a wider data type is always available on every platform. Check numeric type limits and the language's overflow semantics.

## 17. Modular Multiplication by Add-and-Double

If no numeric type wide enough to hold the product \(xy\) is available, \(xy\bmod m\) can be computed by the add-and-double method.

With \(0\le x,y<m\), represent \(y\) in binary. Maintain result as the sum of selected parts modulo \(m\), x as \(x_0\cdot2^i\bmod m\), and y as the unprocessed binary part.

### Pseudocode

~~~text
MUL-MOD-ADD-DOUBLE(x, y, m):
    require 0 <= x < m
    require 0 <= y < m
    require m > 0

    result = 0

    while y > 0:
        if y is odd:
            result = ADD-MOD(result, x, m)

        x = ADD-MOD(x, x, m)
        y = floor(y / 2)

    return result
~~~

### Correctness

The invariant after each step is:

\[
result+x\cdot y\equiv x_0y_0\pmod m,
\]

where \(x_0,y_0\) are the two original inputs. If \(y\) is odd, we move one copy of \(x\) into result; then replace \(x\) with \(2x\) and \(y\) with \(\lfloor y/2\rfloor\). The congruence sum stays unchanged. When \(y=0\), we have \(result\equiv x_0y_0\pmod m\).

### Cost

The loop runs \(O(\ell(y))\) times. On sufficiently wide fixed integers, addition and comparison can be \(O(1)\) in the machine-word model. On \(b\)-bit large integers, each modular addition takes \(O(b)\) bit operations, so a simple bound is \(O(b\ell(y))\).

This method avoids the \(2b\)-bit product, yet can be slower than hardware multiplication or fast multiplication algorithms.

## 18. Fast Reduction with Barrett and Montgomery

In applications performing very many modular multiplications with the same modulus, repeated remainder-division cost can be significant. Precomputation techniques help replace general division with multiplications, bit shifts, and adjustments.

### Barrett Reduction

Barrett reduction precomputes an approximate reciprocal of the modulus in a power-of-two base. When a product needs reduction, the algorithm multiplies by the precomputed constant to estimate the quotient, then adjusts the remainder with a few subtractions.

Idea:

- Precompute once for modulus \(m\).
- Use the precomputed value to estimate the quotient of \(x/m\).
- Subtract the estimated multiple of \(m\).
- Adjust to obtain the canonical remainder.

Exact bounds depend on operand width and base choice. Do not use a Barrett formula without checking boundary conditions on the product and approximate quotient.

### Montgomery Multiplication

Montgomery multiplication represents numbers in a special residue system based on \(R\), usually choosing \(R=2^w\) such that \(\gcd(R,m)=1\). Multiplication in Montgomery representation permits reduction via word operations and bit shifts, avoiding general division on every multiplication.

This technique typically fits when the modulus is fixed across many multiplications, the modulus is odd to satisfy Montgomery's common condition, and there are many modular exponentiations or repeated multiplications. The cost of converting into and out of Montgomery representation must be amortized over subsequent operations.

Barrett and Montgomery optimize constants or improve how reduction is executed in a specific model. When analyzing bit complexity, one still must count operand bit counts, multiplication cost, and precomputation cost.

## 19. Fixed-Width Integer and Big-Integer Models

### Fixed-Width Integers

A \(w\)-bit numeric type represents only a finite range of values. An operation may raise an error on overflow, saturate at the maximum/minimum value, wrap around modulo \(2^w\), or have undefined behavior in some languages and cases.

Consult the documentation of the language and data type in use. Do not assume all numeric types handle overflow identically.

### Arbitrary-Length Integers

Big integers expand bit counts as needed. Multiplication, division, and modulo return exact mathematical results, yet time and memory depend on operand lengths.

If a modulo operation receives an \(n\)-bit number and a \(b\)-bit modulus, cost is no longer constant. Analysis must use appropriate bit-arithmetic bounds.

| Situation | Appropriate model |
|---|---|
| Counters and indices always fit in machine words | Word-RAM |
| Inputs are very large integers | Bit complexity |
| Cryptographic algorithms processing large keys | Bit complexity and big-arithmetic implementation model |
| Analyzing only abstract operation count | Explicitly stated arithmetic model |
| Needing actual CPU performance measurements | Benchmark on specific data types and hardware |

## 20. Combined Example: Computing \(a^e\bmod m\) with Large Inputs

Suppose \(a\) has \(N\) bits, \(e\) has \(L\) bits, \(m\) has \(b\) bits, and \(m>1\). We want to compute \(a^e\bmod m\).

### Step 1: Normalize Base

Compute \(a_0=a\bmod m\). With schoolbook remainder division, if \(N\ge b\), cost is bounded by \(O(Nb)\). Result \(a_0\) has at most \(b\) bits.

### Step 2: Binary Exponentiation

Run squaring and multiplying on \(a_0\). The iteration count is \(L\), since the exponent has \(L\) bits. Each modular multiplication processes two remainders below \(m\), producing a product of at most about \(2b\) bits and reducing.

### Step 3: Total Cost

With schoolbook multiplication and division, each modular multiplication costs \(O(b^2)\). There are \(O(L)\) modular multiplications, so:

\[
\boxed{T(N,L,b)=O(Nb+Lb^2).}
\]

This is a simple bound under the schoolbook division and multiplication model. If using fast arithmetic algorithms, replace corresponding terms with appropriate \(M\) and \(D\) bounds.

### Memory

The algorithm holds a constant number of numbers of at most about \(2b\) bits during each multiplication, along with the \(L\)-bit exponent. Thus auxiliary memory can be kept at \(O(L+b)\) bits, excluding multiplication/division workspace. The algorithm does not need to store all of \(a^e\).

## 21. Procedure for Analyzing a Modular Expression

When reading a formula or code snippet with remainder operations, follow these steps:

1. **Identify modulus:** check \(m\ne0\), and if using standard Euclidean remainder assume \(m>0\).
2. **Record input lengths:** set \(n=\ell(a)\), \(b=\ell(m)\), along with lengths of other operands.
3. **Determine sign semantics:** check the language's remainder operator and normalize if needed.
4. **Track each operation:** compute bit counts of sums, products, quotients, and remainders before/after each step.
5. **Identify reduction points:** see whether modulo is taken after every multiplication/addition or only at the end.
6. **Choose arithmetic algorithm:** schoolbook division, schoolbook multiplication, fast multiplication, Barrett, Montgomery, or add-and-double.
7. **Compute bit cost:** sum the costs of each operation by operand length at execution time.
8. **Check overflow:** determine whether the data type can hold intermediate values.
9. **Analyze memory:** compute bits needed to store operands and workspace.
10. **State assumptions:** specify whether bounds are bit-level, machine-word, worst-case, or expected.

### Presentation Template

"Let \(b=\ell(m)\). Before each multiplication, both operands are normalized into \([0,m-1]\), so the product has at most \(2b\) bits. Using schoolbook multiplication and division, each modular multiplication requires \(O(b^2)\) bit operations. The algorithm performs \(O(\ell(e))\) modular multiplications, so the exponentiation part costs \(O(\ell(e)b^2)\) bit operations, plus the cost of reducing the input base."

## 22. Common Mistakes

**Treating remainder as always \(O(1)\).** Appropriate only in fixed-word models. For large integers, cost depends on bit count.

**Considering only the final remainder.** The product before modulo can require nearly twice as many bits as the modulus.

**Multiplying first and reducing afterward.** If the product overflows a fixed numeric type, modulo afterward cannot recover the correct result.

**Not normalizing negative numbers.** Languages may differ on remainder sign. State the convention and bring results into \([0,m-1]\) if needed.

**Forgetting the non-zero modulus condition.** Remainder division by \(0\) is undefined.

**Assuming a \(b\)-bit remainder implies the computation only processes \(b\) bits.** The dividend may be \(n\) bits long; remainder cost still depends on \(n\).

**Ignoring quotient size.** When analyzing division, the quotient can be many bits long and division algorithms must determine quotient bits or equivalents.

**Computing powers directly.** The value \(a^e\) can have bit count proportional to \(e\), whereas binary exponentiation keeps remainders small.

**Reducing too infrequently.** In products of many factors or sums of many products, accumulators can grow rapidly. Reduce frequently when congruence properties allow.

**Dividing in congruences without checking invertibility.** One may cancel a factor only when it has a modular inverse, equivalent to being coprime with the modulus.

**Confusing bit count with numerical value.** A loop of \(m\) iterations is not polynomial in \(\ell(m)\) if \(m\) is binary-encoded and can be huge.

**Using time bounds without stating arithmetic algorithms.** Multiplication/division bounds depend on schoolbook versus fast algorithms and operand lengths.

## 23. Self-Check Exercises

### Exercise 1 — Definition of Modulo

For \(m>0\), what condition defines the Euclidean remainder \(r=a\bmod m\)?

**Answer:**

\[
a=qm+r,\qquad0\le r<m
\]

where \(q,r\) are the unique integers satisfying the condition.

### Exercise 2 — Remainder Bit Count

Modulus \(m\) has \(b\) bits. At most how many bits does the canonical remainder \(r\) need?

**Answer:** At most \(b\) bits because \(0\le r<m<2^b\).

### Exercise 3 — Product Size

Two numbers both have \(b\) bits. At most how many bits does their product need?

**Answer:** At most \(2b\) bits.

### Exercise 4 — Remainder Division Cost

The dividend has \(n\) bits, and the divisor has \(b\) bits. What is the simple bound of schoolbook binary division?

**Answer:** \(O(nb)\) bit operations when \(n\ge b\), because there are \(n\) bit-processing steps and each step compares/subtracts at most \(O(b)\) bits.

### Exercise 5 — Negative Number Modulo

Under Euclidean division, what does \(-29\bmod6\) equal?

**Answer:** \(1\), because \(-29=(-5)\cdot6+1\) and \(0\le1<6\).

### Exercise 6 — Reducing Before Multiplication

Why can \(ab\bmod m\) be replaced by \(((a\bmod m)(b\bmod m))\bmod m\)?

**Answer:** Because congruence preserves multiplication; replacing a number by one congruent to it does not change the residue class of the product.

### Exercise 7 — Product Size After Normalization

Two remainders are both smaller than a \(b\)-bit modulus \(m\). How many bits can their product before modulo need?

**Answer:** At most about \(2b\) bits.

### Exercise 8 — Binary Exponentiation

Exponent \(e\) has \(L\) bits. How many modular multiplications does squaring and multiplying need?

**Answer:** \(O(L)\), because each iteration processes one exponent bit and performs at most two modular multiplications.

### Exercise 9 — Modular Exponentiation Complexity

If one \(b\)-bit modular multiplication costs \(O(b^2)\), how much does modular exponentiation with an \(L\)-bit exponent cost?

**Answer:** \(O(Lb^2)\), plus the cost of normalizing the input base.

### Exercise 10 — Overflow

Why can the product \(x\cdot y\) modulo \(m\) be wrong even though the mathematical result is smaller than \(m\)?

**Answer:** The product can overflow before the remainder is taken. The remainder is computed from the overflowed value, not the true mathematical product.

### Exercise 11 — Modular Inverse

When does \(a\) have a modular inverse modulo \(m\)?

**Answer:** If and only if \(\gcd(a,m)=1\).

### Exercise 12 — Overflow-Free Modular Multiplication

The add-and-double method requires an iteration count proportional to what quantity?

**Answer:** The bit count of the multiplier operand \(y\), i.e., \(O(\ell(y))\), because each iteration right-shifts \(y\) by one bit.

## 24. Lesson Completion Criteria

You have mastered modulo operations and intermediate value sizes when you can:

- Define Euclidean remainder and handle positive moduli properly.
- Distinguish mathematical modulo from signed remainder in programming languages.
- Compute bit counts of remainders, quotients, sums, and products.
- Explain remainder-division cost in the bit complexity model.
- Distinguish the \(O(1)\) assumption of machine words from large integers.
- Use congruence properties to reduce operands before multiplying.
- Analyze modular multiplication by intermediate product size.
- Analyze modular exponentiation by the bit counts of exponent and modulus.
- Recognize overflow before the remainder step.
- Describe the add-and-double method for safe modular multiplication.
- Explain the role of the Euclidean algorithm and modular inverses.
- Write time and memory bounds in terms of operand bit counts.

Modulo brings results back into a small range, yet does not automatically make the computation cheap. For accurate analysis, track the bit-length of each operand and intermediate value before reduction, choose an appropriate cost model, and ensure numeric types can represent products or use a safe alternative algorithm.
