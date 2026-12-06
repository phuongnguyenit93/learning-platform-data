# Division, remainder, and operand-length-dependent costs

In an ordinary program, integer division is often written as a single operation: `q = a / b`. However, if `a` and `b` are arbitrary-length integers, the cost of division depends on the number of bits of both operands. Dividing two 32-bit numbers, dividing two numbers thousands of bits long, and dividing a very long number by a small number are different tasks.

Division and remainder are usually computed simultaneously. Given two non-negative integers A and B, B > 0, we find quotient Q and remainder R such that:

~~~text
A = Q * B + R
0 <= R < B
~~~

The bit-length of A determines the number of quotient positions that may have to be determined; the bit-length of B determines the cost of comparison and subtraction at each step. Therefore, merely writing "division is O(1)" may be true in the word-RAM model with fixed machine words, yet does not accurately describe the bit cost of large integers.

This lesson belongs to the **Bit Complexity** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while incorporating lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

## Learning Objectives

After this lesson, you can:

- Define quotient and remainder, and verify the relationship between them.
- Distinguish the bit-length of the dividend from that of the divisor.
- Describe the binary long division algorithm and count bit-processing steps.
- Derive the cost in terms of the lengths of both operands, even when they differ greatly.
- Explain why dividing by a constant or a power of two can be cheaper than general division.
- Distinguish division cost in word-RAM from bit cost of arbitrary-length integers.
- Recognize the effects of negative numbers, zero, input representation, and output size.

## 1. Quotient and Remainder

With A a non-negative integer and B a positive integer, Euclidean division uniquely determines two integers Q and R satisfying:

~~~text
A = Q * B + R
0 <= R < B
~~~

Q is the integer quotient, and R is the remainder. Integer division returns Q; the modulo/remainder operation returns R. Many processors and libraries compute both values in the same process because the steps determining the quotient also produce the intermediate remainder.

### Example

We have:

~~~text
53 = 10 * 5 + 3
53 / 5 = 10
53 mod 5 = 3
~~~

A quick check is always to substitute the results into A = Q*B + R and verify 0 <= R < B. If an algorithm returns R greater than or equal to B, or the reconstruction identity fails, the division result is wrong.

### Why Is the Remainder Always Smaller Than the Divisor?

If R >= B, we can increment the quotient by one and reduce the remainder by B:

~~~text
A = Q*B + R = (Q+1)*B + (R-B)
~~~

Thus the original pair Q,R would not be the unique pair satisfying the canonical condition. The constraint 0 <= R < B selects exactly one quotient and one remainder.

## 2. Bit-Length of Operands

For a positive integer X, the bit-length L(X) is the number of bits in the binary representation without leading zeros. If X has the form:

~~~text
X = x_(k-1) ... x_1 x_0,  x_(k-1) = 1
~~~

then L(X) = k and:

~~~text
2^(k-1) <= X < 2^k
~~~

Let:

- a = L(A): number of bits of the dividend.
- b = L(B): number of bits of the divisor.

For example, A = 53 has representation `110101` so a = 6. B = 5 has representation `101` so b = 3.

Bit-length measures representation size, not the decimal value of the number. A number with hundreds of decimal digits can need hundreds or thousands of bits; big-integer arithmetic algorithms must process those bits.

### Relationship Between a and b

There are three basic cases:

1. **a < b:** A < B, so Q = 0 and R = A.
2. **a = b:** the quotient can be 0 or 1, depending on whether A is smaller than B.
3. **a > b:** the quotient can have at most a-b+1 bits.

The third case requires the most long-division steps when the gap a-b is large. The bit count of the quotient does not exceed a-b+1 because:

~~~text
A < 2^a, B >= 2^(b-1)
A/B < 2^(a-b+1)
~~~

If A >= B, the quotient has at least one bit; if A < B, the quotient equals 0 and the algorithm can finish after the comparison step.

## 3. Binary Long Division Algorithm

Binary long division works analogously to long division in base 10. We read bits of A from left to right, maintaining a temporary remainder R. Each time a new bit is brought into R, we decide the next bit of the quotient.

Suppose the next bit of A is x. Update the temporary remainder:

~~~text
R_temp = 2*R + x
~~~

If R_temp >= B, write quotient bit 1 and subtract B; otherwise, write quotient bit 0:

~~~text
if R_temp >= B:
    quotient_bit = 1
    R = R_temp - B
else:
    quotient_bit = 0
    R = R_temp
~~~

After processing all bits of A, the written bits form Q and R is the final remainder. At each step, the key invariant is that the processed prefix of A equals the generated quotient part multiplied by B plus the current R; simultaneously 0 <= R < B.

### Why Is the Invariant Preserved?

Suppose after an input prefix we have P = Q_prefix*B + R, with 0 <= R < B. Bringing in the next bit x corresponds to replacing P with P_next = 2P+x. Then:

~~~text
P_next = (2*Q_prefix)*B + (2*R+x)
~~~

Set R_temp = 2R+x. Because R < B, we have R_temp < 2B. Thus B needs to be subtracted at most once. If R_temp >= B, the new quotient bit is 1 and the new remainder is R_temp-B; otherwise, the new quotient bit is 0 and the remainder stays unchanged. In both cases, the new remainder lies in [0,B).

## 4. Step-by-Step Example: 53 Divided by 5

We divide `110101₂` by `101₂`. The dividend has a = 6 bits, and the divisor has b = 3 bits.

| Bit brought in | Temporary remainder before decision | Compared with `101₂` | Quotient bit | Remainder after step |
| --- | --- | --- | --- | --- |
| 1 | `1₂` | Less than | 0 | `1₂` |
| 1 | `11₂` | Less than | 0 | `11₂` |
| 0 | `110₂` | Greater than or equal to | 1 | `1₂` after subtracting `101₂` |
| 1 | `11₂` | Less than | 0 | `11₂` |
| 0 | `110₂` | Greater than or equal to | 1 | `1₂` after subtracting `101₂` |
| 1 | `11₂` | Less than | 0 | `11₂` |

The quotient bits are `001010₂`; stripping leading zeros gives `1010₂` = 10. The remainder is `11₂` = 3. Check:

~~~text
53 = 10 * 5 + 3
0 <= 3 < 5
~~~

The example illustrates that each bit of the dividend is processed once, yet each iteration also requires comparing and possibly subtracting a number of up to b bits. The number of iterations and the cost per iteration are two separate factors.

The table illustrates scanning all a bits, which can produce some leading 0 bits in the quotient. The pseudocode in a later section packs the first b-1 bits into the initial remainder and skips quotient decisions guaranteed to be 0; therefore the number of iterations actually needed is a-b+1.

## 5. Counting the Bit Cost of Long Division

We analyze the case A >= B > 0, with a >= b >= 1.

### 5.1. Number of Processing Iterations

The quotient has at most a-b+1 bits. The long division algorithm must decide at most one quotient bit per corresponding position. Thus the number of iterations is:

~~~text
iterations <= a - b + 1
~~~

When a = b, one only needs to check whether A is smaller than B and possibly subtract B at most once. When a is much larger than b, the number of quotient bits and iterations increases.

### 5.2. Cost in One Iteration

Before the loop, forming the initial remainder from the first b-1 bits takes O(b) bit operations. In each iteration, the temporary remainder has at most b+1 bits because the previous remainder was smaller than B, then we shift left by one bit and append the new bit. Comparing R_temp with B takes O(b) bit operations. If R_temp >= B, subtraction also takes O(b) bit operations using standard binary subtraction.

Shifting left and adding one bit can be performed via operations on the bit representation; even if the entire remainder storage must be copied or shifted, the cost still does not exceed O(b) in one iteration. Therefore the cost per iteration is O(b).

### 5.3. Total Cost

Multiplying the number of iterations by the cost per iteration:

~~~text
T_div(a,b) = O((a - b + 1) * b), khi a >= b >= 1
~~~

The output has at most a-b+1 bits for the quotient and b bits for the remainder. Writing the output costs O(a) bit operations, which is already absorbed in the upper bound when a >= b >= 1. Since a-b+1 <= a, we also have the simplified bound:

~~~text
T_div(a,b) = O(a*b), khi a >= b >= 1
~~~

The O(ab) bound is convenient when an easy-to-remember expression is needed. The O((a-b+1)b) bound shows more clearly the effect of length difference: if a-b is small, the bound can be near linear in b; if a-b = Theta(a) and b = Theta(a), the bound can be O(a^2). Therefore, merely knowing a and b are of the same order is not enough to conclude the tightest cost.

### 5.4. When the Divisor Is Longer Than the Dividend

If a < b then A < B, so Q = 0 and R = A. Once the lengths of both operands are known, the algorithm does not need to run subtraction loops. If the model includes reading input data and writing results, the read/write cost can be O(a+b); if lengths are already available as metadata and the output can reuse the representation of A, the arithmetic computation needs only a length comparison.

Therefore, the formula O((a-b+1)b) applies only to the A >= B branch; one must not substitute a negative a-b and apply that formula to all inputs.

### Summary Table of Cases

| Length condition | Result | Typical long-division cost |
| --- | --- | --- |
| a < b | Q = 0, R = A | Length comparison; O(a+b) if including input/output read/write |
| a = b | Q in {0,1} | O(b) to compare and possibly subtract |
| a > b | Q has at most a-b+1 bits | O((a-b+1)b) |

## 6. Division by Small Numbers and by Powers of Two

Not every division requires the same cost. The structure of the divisor can allow a simpler algorithm.

### 6.1. Division by a Fixed-Length Number

Suppose B is a small positive constant that does not change as a grows. One can process A from high bit to low bit, keeping a temporary remainder r and generating each quotient digit. At each position, compute:

~~~text
t = 2*r + bit
quotient_bit = floor(t / B)
r = t mod B
~~~

Because B is fixed, r is always smaller than B and operations on r have constant size. We process a bits of A, so division by a constant costs O(a) bit operations. If B is a small integer provided as part of the input, one must add the cost of reading B's representation; when B has a variable b bits, b can no longer be treated as a constant.

### 6.2. Division by 2^k

For a non-negative integer A, dividing by 2^k is equivalent to right shifting by k bits:

~~~text
Q = floor(A / 2^k) = A >> k
R = A mod 2^k = k bit thấp của A
~~~

Example:

~~~text
A = 11010110₂
k = 3
Q = 11010₂
R = 110₂
~~~

We have 214 = 26*8 + 6. The division needs no general comparison and subtraction steps. However, if representing the quotient or remainder as a new bit string, constructing the output still takes time proportional to the number of output bits. With representations supporting views or slices, some operations can merely adjust start/end positions and be cheaper; one should not assume copy cost is 0 by default.

### 6.3. Division by Numbers of Special Form

Other divisors have favorable structure, such as small numbers, powers of two, or numbers whose form allows multiplication by a precomputed reciprocal. However, precomputation cost, precision, and intermediate bit count must be accounted for. An optimization for a fixed constant does not automatically apply to a divisor that changes on every call.

## 7. Does Remainder Have the Same Cost as Division?

In long division, each step produces a quotient bit and updates the remainder. Upon completion, we have both Q and R. Therefore, if an implementation returns both quotient and remainder simultaneously, the asymptotic cost remains the cost of division.

If only R = A mod B is needed, the algorithm usually still must determine the subtractions of B to update the remainder. With classical long division, omitting writing the quotient bits does not eliminate the subtraction decision steps, so the upper bound remains O((a-b+1)b) when A >= B.

If only Q is needed, the algorithm also must perform comparisons and subtractions to decide quotient bits. General division and remainder therefore have the same cost order in this model.

### Remainder by a Power of Two

If B = 2^k, the remainder is simply the low k bits of A. It can be extracted with a bit mask:

~~~text
R = A AND (2^k - 1)
~~~

This is a very cheap operation on fixed machine words. For large integers, cost still depends on the number of bits to read or copy to create the result; if merely creating a view on the representation, cost may differ.

## 8. Signed Integer Division

For negative numbers, the convention for division and remainder must be specified before analysis. A common mathematical convention is Euclidean division, in which:

~~~text
A = Q*B + R
0 <= R < |B|
~~~

Some programming languages instead define integer division by truncating the quotient toward 0; in that case the remainder can take the sign of the dividend. Other languages use floor division and set the remainder sign to match the divisor. Therefore, the result of `%` or an equivalent operator can differ when negative operands are present.

### Example of Convention Differences

With A = -17 and B = 5:

- Truncation toward 0: Q = -3, R = -2 because -17 = (-3)*5 + (-2).
- Euclidean division: Q = -4, R = 3 because -17 = (-4)*5 + 3.

Both pairs properly reconstruct A = Q*B+R, yet only the second pair satisfies 0 <= R < |B|.

### Bit Cost

One can take absolute values, perform unsigned division, and then adjust the signs of Q and R according to the convention. Taking absolute values and adjusting signs take linear time in representation length. Thus, for general division on signed integers, sign handling does not change the bit-cost order of unsigned division; however, the convention must be specified clearly for the result to be correct.

A special case is that the smallest integer in two's complement representation may not have an absolute value representable in the same signed width. Fixed-width integer implementations must handle overflow or widen the data type before taking the absolute value.

## 9. Long Division Algorithm in Pseudocode

The following pseudocode processes two non-negative integers as bit strings without leading zeros (except for 0 itself). First handle the case A < B. When A >= B, we preload the first b-1 bits into the initial remainder; this prefix is guaranteed smaller than B. Each remaining iteration produces one quotient bit. `compare` and `subtract` are operations on bit strings.

~~~text
function divide_binary(A_bits, B_bits):
    require B_bits != 0
    a = length(A_bits)
    b = length(B_bits)
    if a < b or (a == b and A_bits < B_bits):
        return (0, A_bits)

    Q_bits = empty
    R_bits = integer_value(first b-1 bits of A_bits)

    for bit in A_bits starting at position b:
        R_bits = (R_bits << 1) + bit
        if R_bits >= B_bits:
            R_bits = R_bits - B_bits
            append 1 to Q_bits
        else:
            append 0 to Q_bits

    remove leading zeros from Q_bits
    return (Q_bits, R_bits)
~~~

The pseudocode prioritizes expressing the idea. An efficient implementation needs to choose how to store bit strings and avoid unnecessary allocations and copies in each iteration. Whether using bit arrays, byte arrays, or machine words, analysis must translate operations on the representation into bit operations.

### Correctness Proof

We prove by induction on the number of bits of A processed.

**Base case:** after bringing the first b-1 bits into the initial remainder, the prefix P0 has value less than 2^(b-1). Because B has b bits, B >= 2^(b-1), hence P0 < B. Set Q_prefix = 0 and R = P0; we have P0 = Q_prefix*B+R and 0 <= R < B.

**Inductive step:** assume the processed prefix P satisfies P = Q_prefix*B+R and 0 <= R < B. Let x be the next bit. The new prefix is P_next = 2P+x. Substitute the expression for P:

~~~text
P_next = (2*Q_prefix)*B + (2*R+x)
~~~

Since 0 <= R < B and x is in {0,1}, we have 0 <= 2R+x < 2B. Thus R_temp = 2R+x can only be smaller than B or lie in [B,2B). If smaller than B, the new quotient bit is 0 and R_temp is kept. Otherwise, the new quotient bit is 1 and B is subtracted exactly once. The new remainder always belongs to [0,B), so the invariant is preserved.

After processing all remaining a-b+1 bits, the prefix P is A itself. The invariant becomes A = Q*B+R with 0 <= R < B. By the uniqueness of Euclidean division, Q and R are the correct quotient and remainder.

## 10. Faster Division Algorithms

Long division is easy to understand and has an O((a-b+1)b) bound when the dividend has a bits, the divisor has b bits, and a >= b. If a=b=n, the quotient can only be 0 or 1 so only a comparison and possibly one subtraction are needed, at O(n) cost. If a=Theta(n) and b=Theta(n) while a-b=Theta(n), the quotient bit count is also on the order of n and the long division bound becomes O(n^2). When n is very large and the quotient has many bits, big-integer libraries may use faster algorithms.

### 10.1. Division Based on Fast Multiplication

One approach is to approximate the reciprocal 1/B, then multiply by A to estimate the quotient. One can refine the estimated quotient via multiplication and comparison to obtain the exact quotient, then compute R = A-QB.

If M(n) is the cost of multiplying two n-bit numbers, fast division algorithms can achieve cost of the same order O(M(n)) under suitable models and technical conditions, for example when the dividend has size up to 2n bits, the divisor has n bits, and the quotient can have size around n bits. For instance, when using classical multiplication M(n)=O(n^2), the asymptotic benefit does not differ in order from long division in this regime. When using fast multiplication, division can also be improved. With two operands both of exactly n bits, the O(n) bound from the a=b case remains the more appropriate bound.

This is a high-level description: reciprocal-based algorithms must manage precision, rounding errors, and adjustment steps. One cannot simply take an approximate value of 1/B and skip checking, because a quotient off by one unit will make the remainder fail 0 <= R < B.

### 10.2. Block Division and Recursive Division

Practical algorithms can split operands into blocks or half-lengths, estimate partial quotients, and combine results. This approach leverages multiplication and subtraction on large blocks. Cost analysis must include block formation, positional shifting, intermediate multiplications, and adjustments.

### 10.3. Why Might Libraries Switch Algorithms by Size?

For small numbers, the setup cost of a fast algorithm can outweigh the benefit. A big-integer library often uses long division for short operands and switches to another division algorithm when bit counts exceed a threshold. The threshold depends on architecture, storage layout, compiler optimizations, and library version.

Therefore, an empirical timing curve may have multiple regions: a machine-word region, a multi-word long-division region, and a fast-division region. One should not assume a single formula accurately describes every size.

## 11. Bit Model and Word-RAM Model

The two models can assign different costs to the same operator.

### Word-RAM

In word-RAM, a machine word has w bits and primitive operations on one word are usually counted as O(1), provided values and addresses stay within the allowed model range. If both A and B fit in one word, hardware division can be viewed as a constant-time operation in this abstract model.

If A or B requires multiple words, dividing a large integer must execute multiple operations on the words. Then the word count of each operand becomes a parameter and cost grows with size.

### Bit Model

The bit model counts bit operations or the cost of processing bit representations. With an a-bit dividend and a b-bit divisor, long division has an O((a-b+1)b) bound when a >= b >= 1. This bound shows clearly why arbitrary-length integer division cannot be treated as O(1).

### Do Not Mix Both Conclusions

Both of the following statements can be true:

- "Dividing two 64-bit integers using the CPU division instruction costs O(1)" in the fixed-word-width word-RAM model.
- "Dividing an at most 2n-bit dividend by an n-bit divisor using long division has an O(n^2) bound" in the bit model, when the quotient can be around n bits long.

The first statement treats a machine word as a primitive unit. The second counts the work inside a multi-bit representation. When reporting complexity, explicitly state the model and operand width.

## 12. Reading Bounds by Operand Length

The formula O((a-b+1)b) helps compare situations that a single variable n cannot express.

| Dividend length a | Divisor length b | Maximum quotient bits | Long division bound |
| --- | --- | --- | --- |
| 1,000 | 1 | 1,000 | O(1,000) |
| 1,000 | 10 | 991 | O(9,910) |
| 1,000 | 500 | 501 | O(250,500) |
| 1,000 | 999 | 2 | O(1,998) |
| 1,000 | 1,000 | 1 | O(1,000) |

The numbers in the table are the product of maximum iterations and bits processed per iteration, not time in seconds. They make two factors clear:

- Small b: each iteration is cheap, yet there can be many quotient bits.
- b close to a: each iteration processes more bits, yet the number of iterations is small.

For fixed a, the expression (a-b+1)b reaches its largest order when b is around half of a, so the worst case over b is O(a^2). However, not every pair of a-bit numbers needs quadratic work; if b=a, at most one a-bit subtraction is needed.

### Example Comparing Two Problems

**Problem A:** divide a 1,000-bit number by a 10-bit number. The quotient can be nearly 991 bits long. Long division processes nearly 991 iterations, each working on at most around 10 bits.

**Problem B:** divide a 1,000-bit number by a 1,000-bit number. If A >= B, the quotient is 1; if A < B, the quotient is 0. One comparison and possibly one subtraction suffice. Both problems have a 1,000-bit dividend, yet the divisor changes the iteration count and total cost.

## 13. Reading, Conversion, and Result Construction Costs

Division analysis usually assumes both operands are already in a suitable binary representation. In real applications, data may arrive as decimal strings, network bytes, or big-integer structures.

### 13.1. Reading Input

If input is supplied as bit strings, reading the entire two operands can take O(a+b) time. If lengths are already stored in metadata, length comparison can be cheaper, yet receiving data from a file or network still carries its own cost.

### 13.2. Converting from Decimal to Binary

If A and B are entered as strings of decimal digits, the program must parse the strings and convert to an internal integer representation. Conversion cost depends on digit count, multiplication/division algorithms used during parsing, and storage layout. One should not arbitrarily include or omit this cost; clearly state whether the benchmark measures from input strings or measures division separately after operands exist.

### 13.3. Writing Quotient and Remainder

The quotient has at most a-b+1 bits when A >= B; the remainder has at most b bits. If they must be output as binary strings, writing the output alone takes time linear in the total number of output bits. If outputting in decimal, base conversion has a different cost and must be counted separately.

Therefore, two benchmarks may report two different quantities:

- **Arithmetic core time:** starts when A and B are already in internal integer form, ends when Q and R are produced.
- **End-to-end time:** includes reading, parsing, representation conversion, division, and output formatting.

## 14. Applications of Division and Remainder

### 14.1. Base Conversion

To convert a non-negative integer A to base c, repeat remainder division:

~~~text
while A > 0:
    digit = A mod c
    A = A div c
    emit digit
~~~

Digits are generated from lowest to highest, so reversing or buffering is usually needed. Suppose c >= 2 is a constant and initially A has a bits. Each remainder division can process linearly in the current bit count. The number of iterations equals the number of digits of A in base c, approximately a/log_2(c), and each division reduces the quotient length by about log_2(c) bits. With this sequential division, the total bit cost is the sum of operand lengths across iterations, of order O(a^2/log_2(c)) when c is fixed. One cannot mechanically multiply one division cost by the number of iterations without considering shrinking size.

### 14.2. Modular Arithmetic

Remainder operations appear in hashing, divisibility checks, congruences, and cryptography. An operation like:

~~~text
r = (x * y) mod m
~~~

can consist of a multiplication creating a longer intermediate number, followed by division or modular reduction. If x and y are each n bits, the product can need up to 2n bits. Thus cost depends not only on the length of m, yet also on intermediate number length and multiplication/division algorithms.

In cryptography, operands can have thousands of bits and modulo is repeated many times. A small cost factor per operation can strongly affect total time. Specialized algorithms like Montgomery reduction or Barrett reduction alter modular reduction using precomputation or multiplications; cost must be analyzed by number length and modulus reuse count.

### 14.3. Dividing to Extract Data Fields

Some formats encode multiple fields inside a single integer. Division and remainder by a base or field size can separate high and low parts. If the base is a power of two, bit shifts and masks are usually suitable; otherwise, general division/remainder or operations optimized for constants are needed.

## 15. Empirical Measurement of Division Cost

Benchmarking large-integer division requires controlling both dividend and divisor lengths. Increasing A's length while keeping B at a single size will not reveal the algorithm's full characteristics.

### 15.1. Data Design

Groups can be selected:

- Fixed a, varying b from 1 to a.
- Fixed b, increasing a.
- Both a and b increasing while keeping a-b constant.
- Both a and b increasing with a-b = Theta(a).
- A < B, A = B, A slightly larger than B, and A/B having a long quotient.
- Divisor is a constant, power of two, general odd number, or number with special bit patterns.

Data should include both divisible and non-divisible cases. If the algorithm has branches depending on bit values, generate multiple patterns of the same length to avoid benchmarking only one path.

### 15.2. Metrics to Record

- Division time after operands have been constructed.
- Input reading and conversion time if part of the workload.
- Bit-lengths a and b, and lengths of quotient and remainder.
- Peak memory and allocation counts for large integers.
- Library version, architecture, machine word width, and compilation flags.
- Iteration count, timing distribution, and data initialization method.

Do not reuse identical operands across every measurement if the compiler or library can reuse results or perform special optimizations. Also avoid measuring string formatting time when wanting to know the arithmetic core cost alone.

### 15.3. Interpreting Results

If time grows nearly linearly with a when b is fixed, that matches the O(ab) prediction when b is constant. If b grows alongside a and a-b also grows linearly, long division time can grow nearly quadratically. If two operands have the same length and A >= B, iterations are very few; time mostly comes from comparing and subtracting large numbers.

Benchmarks check the behavior of an implementation on selected data. They do not prove worst-case bounds for all algorithms. Theoretical bounds must rely on models and step-count arguments, while experiments help understand constants and algorithm switching thresholds.

## 16. Edge Cases and Implementation Errors

- **B = 0:** division is undefined. The program must check before executing.
- **A = 0 and B > 0:** Q = 0 and R = 0; the algorithm can return immediately.
- **B = 1:** Q = A and R = 0. No general division algorithm needed.
- **A < B:** Q = 0 and R = A.
- **A = B:** Q = 1 and R = 0.
- **Divisible:** R = 0; this is a data case, not changing the general worst-case bound.
- **Overflow:** in fixed-width integer types, the quotient or intermediate steps can exceed the representable range. Overflow detection, widening, or error reporting must be specified.
- **Smallest signed integer:** its absolute value may not be representable in the same signed type; it must be handled specially before unsigned division.
- **Negative remainder convention:** must follow the definition of the language or interface in use; never assume every `%` operator is Euclidean remainder.

### Checking Results Using the Invariant

After obtaining Q and R, one can verify:

~~~text
A == Q*B + R
0 <= R < B       # với phép chia Euclid và B > 0
~~~

This check has its own arithmetic cost if performed on large integers. In test suites, it is useful for verifying correctness; in production algorithms, rerunning multiplication and comparison after every division is not necessarily required.

## 17. Common Analysis Mistakes

- **Treating division as O(1) in every model:** constant cost applies only when operands fit within a fixed-width machine word and the model treats division as primitive.
- **Recording only the dividend's bit count:** the divisor's bit count b determines comparison/subtraction cost per iteration and how many quotient iterations must run.
- **Using O(ab) while forgetting the condition:** this long-division formula is used for a >= b >= 1; if a < b, the quotient is 0 and handled differently.
- **Confusing quotient length with dividend length:** the quotient has at most a-b+1 bits when A >= B, not always a bits.
- **Saying every division of two n-bit numbers is O(n^2):** if both have the same n bits, the quotient can only be 0 or 1; comparing and possibly subtracting once is O(n).
- **Ignoring output cost:** generating a bit string or decimal string can cost additional linear time or more depending on base conversion.
- **Equating division by a constant with division by a variable b-bit number:** the O(a) bound for division by a constant does not apply when b grows with input.
- **Assuming remainder is always cheaper than division:** for general division, similar steps usually must be executed to determine the remainder.
- **Ignoring negative numbers and zero:** sign conventions and division by zero affect correctness.
- **Benchmarking a single pair of numbers:** results on one operand pair cannot represent every relationship between a and b.

## 18. Self-Check Exercises

### Exercise 1: Determining Quotient and Remainder

Compute the quotient and remainder of 53 divided by 5. Check the Euclidean division condition.

**Answer hint:** Q = 10, R = 3; 53 = 10*5+3 and 0 <= 3 < 5.

### Exercise 2: Operand Lengths

The dividend has a = 1,200 bits, and the divisor has b = 200 bits. At most how many quotient-bit generation iterations does long division take, and what is the cost bound?

**Answer hint:** at most a-b+1 = 1,001 iterations. Each iteration costs O(b) = O(200) bit operations, so the bound is O(1,001*200), or O((a-b+1)b).

### Exercise 3: Two Operands of the Same Length

If A and B both have 2,048 bits, why is it unnecessary to conclude long division takes O(2,048^2)?

**Answer hint:** same bit-length implies A/B < 2. The quotient can only be 0 or 1. Comparing A with B and possibly subtracting once takes O(2,048) bit operations.

### Exercise 4: Division by a Constant

Why can dividing an a-bit number by a fixed positive constant be done in O(a) bit operations using a bit-scanning algorithm?

**Answer hint:** the intermediate remainder is always smaller than the constant B. Each input bit updates a constant-length number and produces one quotient bit, so there are a iterations with constant cost per iteration.

### Exercise 5: Division by a Power of Two

Compute the quotient and remainder when A = 214 is divided by 8. Write the operation using bit shifts.

**Answer hint:** 8 = 2^3. 214 has the form 11010110₂; right shifting by 3 bits gives 11010₂ = 26, and the low three bits are 110₂ = 6. Thus Q = 26, R = 6.

### Exercise 6: Distinguishing Models

A CPU has an instruction dividing two 64-bit integers. Can one conclude dividing two 10,000-bit integers is O(1)?

**Answer hint:** no. The hardware instruction processes operands within a 64-bit word. A 10,000-bit integer needs multiple words and multiple operations. In the bit model, cost depends on a and b.

## Conclusion

Division and remainder must be analyzed by the bit-length of both dividend and divisor. With A having a bits, B having b bits, and A >= B > 0, binary long division generates at most a-b+1 quotient bits; each iteration compares and possibly subtracts an O(b)-bit number. Therefore, the cost bound is O((a-b+1)b), often bounded simply by O(ab). If a < b, the quotient is 0 and the remainder is A.

The lengths of both operands determine the cost regime. Division by a small fixed number can be linear in a; division by a power of two uses bit shifts and extracting low bits; general division can require many iterations and bit operations. For very large numbers and long quotients, fast division algorithms can leverage fast multiplication, yet precision management and result adjustment are needed.

When analyzing a real program, state clearly bit model versus word-RAM, lengths a and b, negative-number convention, reading/conversion/writing costs, and how many times division is called. That enables accurate cost prediction in exact arithmetic, base conversion, modulo processing, and applications using large integers.
