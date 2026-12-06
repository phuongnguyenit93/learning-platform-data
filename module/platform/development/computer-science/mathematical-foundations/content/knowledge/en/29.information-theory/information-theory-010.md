# Hamming distance and error detection and correction

When data is stored or transmitted over an imperfect channel, some bits may flip: a 0 bit becomes 1 or a 1 bit becomes 0. If only the raw bit string is sent, the receiver usually does not know at which positions the data was altered. One way to increase reliability is to add redundant bits according to a structured rule, so that valid strings can be distinguished from corrupted strings.

**Hamming distance** measures the number of differing positions between two strings of the same length. In coding theory, the minimum distance between two valid codewords determines how many bit errors a system can detect or correct. From a simple geometric idea, we construct parity codes, repetition codes, Hamming codes, and decoding methods.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic connects discrete structures, binary algebra, and error probability to the ability to guarantee data correctness in computers and communication networks.

## Learning objectives

After this lesson, learners can:

- Compute the Hamming distance between two strings of the same length.
- Explain Hamming distance as a metric on the space of strings.
- Define a code, codewords, and minimum Hamming distance.
- Prove that a code with minimum distance d can detect up to d−1 errors.
- Prove that the code can correct up to \(\lfloor(d-1)/2\rfloor\) errors.
- Distinguish error detection, error correction, and handling erased positions (erasure).
- Explain nearest-neighbor decoding using Hamming spheres.
- Analyze parity codes, repetition codes, and the Hamming (7,4) code.
- Use a parity-check matrix and syndrome to locate a single bit error.
- Recognize the trade-off between redundant bits, error-correction capability, and code rate.

## 1. Why are error detection and correction needed?

In digital systems, data is usually represented by bit strings. When transmitted over a noisy channel or stored on a faulty device, one or more bits may change.

For example, the sender wants to transmit:

\[
1011001
\]

but the receiver gets:

\[
1001001
\]

The two strings differ at the third position. Without redundant information or checking rules, the receiver may not know the string was altered.

Error-control coding techniques add structure to data:

- **Error detection:** recognizing that the received string is not a valid codeword.
- **Error correction:** identifying and recovering the transmitted codeword, within a guaranteed error limit.
- **Erasure:** the receiver knows clearly which symbol position was lost or unreadable, even though it does not know the original symbol.

Error detection usually requires fewer redundant bits than error correction. One system may only detect errors and request retransmission; another system may correct errors automatically without needing retransmission.

## 2. Hamming distance

### 2.1. Definition

For two strings x and y of the same length n over the same alphabet, the **Hamming distance** \(d_H(x,y)\) is the number of positions at which the two strings have different symbols:

\[
\boxed{
d_H(x,y)=
\left|\{i:x_i\ne y_i,\ 1\leq i\leq n\}\right|
}
\]

Example:

\[
x=101101,\qquad y=100001
\]

The two strings differ at the third and fourth positions, so:

\[
d_H(x,y)=2
\]

Hamming distance is the minimum number of symbol substitutions needed to transform one string into the other.

### 2.2. Examples of computing distance

| String x | String y | Differing positions | \(d_H(x,y)\) |
|---|---|---|---:|
| 0000 | 0000 | None | 0 |
| 0000 | 0100 | 2 | 1 |
| 10101 | 00111 | 1, 4 | 2 |
| 111000 | 000111 | 1, 2, 3, 4, 5, 6 | 6 |

Two identical strings have distance 0. Each differing position contributes exactly 1 to the distance, regardless of what the symbol values are.

### 2.3. Hamming distance and Hamming weight

The **Hamming weight** of a binary string x is the number of 1 bits in x, denoted \(w_H(x)\).

Example:

\[
w_H(101101)=4
\]

For binary strings, if \(0^n\) is the string of n 0 bits, then:

\[
\boxed{d_H(x,y)=w_H(x\oplus y)}
\]

Where \(\oplus\) is bitwise XOR. XOR outputs 1 precisely at positions where the two bits differ.

In particular:

\[
d_H(x,0^n)=w_H(x)
\]

### 2.4. Hamming distance is a metric

Hamming distance satisfies four properties:

1. **Non-negativity:** \(d_H(x,y)\geq0\).
2. **Identity:** \(d_H(x,y)=0\) if and only if \(x=y\).
3. **Symmetry:** \(d_H(x,y)=d_H(y,x)\).
4. **Triangle inequality:** for all x, y, z of the same length:

\[
d_H(x,z)\leq d_H(x,y)+d_H(y,z)
\]

Explanation of the triangle inequality: at every position where x and z differ, at least one of two things must happen: x differs from y or y differs from z. Therefore, the number of differing positions between x and z cannot exceed the sum of the numbers of differing positions in the other two pairs.

Because it satisfies all four properties, Hamming distance is a metric on the set of strings of the same length.

## 3. Codes and codewords

### 3.1. Definition of a code

A **block code** of length n over alphabet \(\Sigma\) is a subset:

\[
C\subseteq\Sigma^n
\]

Each element of C is called a **codeword**. The sender may only select strings belonging to C to transmit.

Example:

\[
C=\{000,111\}
\]

is a binary code of length 3. The two valid codewords are 000 and 111.

If the received string is 101, the receiver knows it does not belong to C. This code can detect some errors because strings altered from the original codeword can fall outside the set of valid codewords.

### 3.2. Minimum Hamming distance

If a code has at least two codewords, the **minimum Hamming distance** of the code is:

\[
\boxed{
d_{\min}(C)=
\min_{\substack{x,y\in C\\x\ne y}}d_H(x,y)
}
\]

This is the smallest distance between two distinct codewords. The larger the minimum distance, the farther apart the codewords are, so more error regions can be distinguished.

For a code with only one codeword, there is no pair of distinct codewords to take the minimum over; standard minimum-distance formulas are considered for codes with at least two codewords.

### 3.3. Example of finding minimum distance

Consider the code:

\[
C=\{0000,\ 0011,\ 1100,\ 1111\}
\]

Every pair of distinct codewords differs in at least 2 positions; for example:

\[
d_H(0000,0011)=2
\]

and:

\[
d_H(0000,1100)=2
\]

Therefore:

\[
d_{\min}(C)=2
\]

## 4. Why does minimum distance determine error-detection capability?

Suppose codeword c is transmitted. The channel alters at most t positions, producing received string r:

\[
d_H(c,r)\leq t
\]

If r is still a valid codeword different from c, call that codeword c'. Then:

\[
d_H(c,c')=d_H(c,r)\leq t
\]

This cannot happen if \(t<d_{\min}\), because the distance between any two distinct codewords is at least \(d_{\min}\).

Therefore, any error that alters from 1 to \(d_{\min}-1\) positions forces the received string to not be a valid codeword.

\[
\boxed{
\text{Guaranteed to detect up to }d_{\min}-1\text{ errors}
}
\]

### 4.1. Limit of error detection

If the number of errors is equal to or greater than \(d_{\min}\), the code can no longer guarantee detecting all cases. An error pattern can transform one codeword into another valid codeword.

That does not mean every error of \(d_{\min}\) or more bits goes undetected. It only means there is no longer an absolute guarantee for every error pattern at that level.

### 4.2. Example

With code \(C=\{000,111\}\):

\[
d_{\min}=d_H(000,111)=3
\]

The code is guaranteed to detect up to:

\[
3-1=2\text{ bit errors}
\]

If 000 is sent and only one or two bits are flipped, the received string differs from both 000 and 111, so the receiver detects the error. If all three bits are flipped, 000 turns into 111, which is also a valid codeword; the code cannot detect that change by itself.

## 5. Why does minimum distance determine error-correction capability?

Error detection only tells us that the received string is invalid. To correct the error, the receiver needs to determine which codeword was most likely sent.

A basic decoding method is to choose the codeword closest to the received string in Hamming distance. We need to ensure that no two codewords could both be the source of a received string when the number of errors does not exceed t.

Suppose a string r lies within distance t of two distinct codewords c and c':

\[
d_H(c,r)\leq t,\qquad d_H(c',r)\leq t
\]

By the triangle inequality:

\[
\begin{aligned}
d_H(c,c')
&\leq d_H(c,r)+d_H(r,c')\\
&\leq2t
\end{aligned}
\]

But the distance between two distinct codewords is at least \(d_{\min}\). To contradict that, we need:

\[
2t<d_{\min}
\]

The largest integer number of errors satisfying this condition is:

\[
\boxed{
t=\left\lfloor\frac{d_{\min}-1}{2}\right\rfloor
}
\]

### 5.1. Error detection and correction: comparison

| Guaranteed capability | Condition on \(d_{\min}\) |
|---|---:|
| Detect up to t errors | \(d_{\min}\geq t+1\) |
| Correct up to t errors | \(d_{\min}\geq2t+1\) |
| Correct up to t errors and additionally detect s errors | \(2t+s<d_{\min}\) |

For example, if \(d_{\min}=5\), the code is guaranteed to detect up to 4 errors and guaranteed to correct up to:

\[
\left\lfloor\frac{5-1}{2}\right\rfloor=2
\]

bit errors.

## 6. Geometry of decoding: Hamming spheres

The space of all binary strings of length n has \(2^n\) elements. We can view each codeword as the center of a Hamming sphere.

The sphere of radius t around codeword c is the set:

\[
B_t(c)=\{r:d_H(c,r)\leq t\}
\]

It contains every string that can be obtained from c after at most t bit errors.

### 6.1. Disjoint spheres

If:

\[
2t<d_{\min}
\]

then the spheres of radius t around distinct codewords do not intersect.

If a string r belonged to both \(B_t(c)\) and \(B_t(c')\), the triangle inequality would give \(d_H(c,c')\leq2t\), contradicting \(d_H(c,c')\geq d_{\min}>2t\).

Therefore, each received string has at most one codeword within radius t. This is precisely why decoding can uniquely correct t errors.

### 6.2. Nearest-neighbor decoding

Given received string r, nearest-neighbor decoding selects:

\[
\hat c=\arg\min_{c\in C}d_H(r,c)
\]

If the minimum distance is achieved by a unique codeword and the errors lie within the guaranteed radius, \(\hat c\) is the transmitted codeword.

If multiple codewords are equally close, the decoder lacks sufficient information to choose with certainty. If the received string lies outside all error-correction spheres, nearest-neighbor decoding may still choose a codeword, but the result is not guaranteed to be correct.

### 6.3. Triple repetition code example

For the code \(C=\{000,111\}\), the two codewords are at distance 3. Each sphere of radius 1 has four strings:

\[
B_1(000)=\{000,001,010,100\}
\]

\[
B_1(111)=\{111,110,101,011\}
\]

The two spheres are disjoint. Every received string with at most one bit error is uniquely assigned to the nearest codeword.

## 7. Parity codes

### 7.1. Parity bit

A simple way to detect errors is to add a bit so that the total number of 1 bits in the codeword is even. This is **even parity**.

With three data bits \(b_1,b_2,b_3\), the parity bit is:

\[
p=b_1\oplus b_2\oplus b_3
\]

The four-bit codeword:

\[
c=(b_1,b_2,b_3,p)
\]

has an even total number of 1 bits.

### 7.2. Example

If the data is 101, the number of 1 bits is 2, so parity bit p = 0. The transmitted codeword is:

\[
1010
\]

If the receiver gets 1000, the number of 1 bits is 1, which is odd. The parity check reports an error.

### 7.3. Minimum distance of a parity code

Two valid codewords have an even number of 1 bits. The XOR of two codewords also has even weight. Therefore, two distinct codewords cannot differ in only a single bit:

\[
d_{\min}\geq2
\]

The code has codewords 0000 and 1100 at distance 2, so for the four-bit parity code:

\[
d_{\min}=2
\]

The code is guaranteed to detect a single bit error, yet cannot correct any bit errors because:

\[
\left\lfloor\frac{2-1}{2}\right\rfloor=0
\]

### 7.4. Limitations of single parity

If two bits are flipped, parity can still remain unchanged. Therefore, a single parity code is not guaranteed to detect errors with an even number of flipped bits.

A parity code does not tell which bit position is wrong. It only indicates whether the total number of 1 bits violates the parity condition.

## 8. Repetition codes

### 8.1. Triple repetition code

The triple repetition code represents one bit by three copies:

\[
0\mapsto000,\qquad1\mapsto111
\]

The code has two codewords and minimum distance:

\[
d_{\min}=3
\]

Therefore, the code:

- Is guaranteed to detect up to 2 bit errors.
- Is guaranteed to correct up to 1 bit error.

### 8.2. Majority decoding

For a received three-bit string, choose the value appearing at least twice:

| Received string | Decoded |
|---|---:|
| 000 | 0 |
| 001 | 0 |
| 010 | 0 |
| 100 | 0 |
| 111 | 1 |
| 110 | 1 |
| 101 | 1 |
| 011 | 1 |

For example, 111 is sent but 101 is received. Only the second bit was flipped; the majority is still 1, so the data is recovered.

If 000 is sent but two bits are flipped and 110 is received, the majority becomes 1. The decoder produces the wrong result. This aligns with the one-error correction limit.

### 8.3. Trade-off

The triple repetition code uses three bits to transmit one bit of information. The code rate is:

\[
R=\frac{k}{n}=\frac13
\]

The code is very easy to understand and can correct one error, but it uses many redundant bits, increasing the capacity required for transmission or storage.

## 9. Linear block codes and check matrices

Parity codes and Hamming codes can be described using linear algebra over the binary field:

\[
\mathbb F_2=\{0,1\}
\]

Addition in \(\mathbb F_2\) is XOR:

\[
1+1=0\pmod2
\]

A linear binary code of length n is a subspace of \(\mathbb F_2^n\). If the code has dimension k, the code has \(2^k\) codewords.

### 9.1. Parity-check matrix

A linear code can be described by a parity-check matrix H. A vector c is a valid codeword when:

\[
\boxed{Hc^T=0}
\]

All matrix operations here are performed modulo 2.

Matrix H has n columns, each corresponding to a bit position. If a bit at position j is flipped, the error vector has a 1 bit at j; multiplying H by the error vector returns the j-th column of H.

### 9.2. Syndrome

For a received vector r, the **syndrome** is:

\[
\boxed{s=Hr^T}
\]

If r is a valid codeword, the syndrome equals the zero vector. If the syndrome is nonzero, r does not satisfy the parity-check conditions.

Suppose:

\[
r=c+e
\]

where c is the transmitted codeword and e is the error vector. Since \(Hc^T=0\):

\[
\begin{aligned}
s
&=Hr^T\\
&=H(c+e)^T\\
&=Hc^T+He^T\\
&=He^T
\end{aligned}
\]

The syndrome depends only on the error pattern, not on the original codeword.

## 10. Hamming (7,4) code

The Hamming (7,4) code is a classic example of a binary code that corrects a single bit error. The code uses 7 bits to transmit 4 information bits, with 3 redundant bits for checking.

### 10.1. Parity-check matrix

Choose the matrix:

\[
H=
\begin{bmatrix}
1&0&1&0&1&0&1\\
0&1&1&0&0&1&1\\
0&0&0&1&1&1&1
\end{bmatrix}
\]

A vector \(c=(c_1,\ldots,c_7)\) is a codeword if:

\[
Hc^T=0
\]

Equivalent to three equations:

\[
c_1+c_3+c_5+c_7=0\pmod2
\]

\[
c_2+c_3+c_6+c_7=0\pmod2
\]

\[
c_4+c_5+c_6+c_7=0\pmod2
\]

The check bits sit at positions 1, 2, and 4; the data bits sit at positions 3, 5, 6, and 7.

### 10.2. Generating a codeword

Suppose the four data bits are:

\[
(c_3,c_5,c_6,c_7)=(1,0,1,1)
\]

From the three check equations:

\[
c_1=c_3+c_5+c_7=1+0+1=0\pmod2
\]

\[
c_2=c_3+c_6+c_7=1+1+1=1\pmod2
\]

\[
c_4=c_5+c_6+c_7=0+1+1=0\pmod2
\]

Thus the codeword is:

\[
\boxed{c=(0,1,1,0,0,1,1)}
\]

Substituting into each check equation yields 0.

### 10.3. Why does Hamming (7,4) correct one error?

The three rows of H have rank 3, so the solution space has dimension:

\[
k=7-3=4
\]

The code has \(2^4=16\) codewords.

The columns of H are seven nonzero and pairwise distinct binary vectors. Because no column is 0, no nonzero codeword of weight 1 exists. Because no two columns are equal, the modulo-2 sum of two distinct columns cannot be 0, so no codeword of weight 2 exists either.

On the other hand, the sum of columns 1, 2, and 3 equals 0, so there is a codeword of weight 3. Therefore:

\[
d_{\min}=3
\]

By the error-correction formula, the code corrects:

\[
\left\lfloor\frac{3-1}{2}\right\rfloor=1
\]

bit error and is guaranteed to detect up to two bit errors.

### 10.4. Using the syndrome to find the error position

Suppose codeword:

\[
c=(0,1,1,0,0,1,1)
\]

is transmitted, but the sixth bit is flipped. The receiver gets:

\[
r=(0,1,1,0,0,0,1)
\]

Compute the syndrome:

\[
s=Hr^T
=\begin{bmatrix}0\\1\\1\end{bmatrix}
\]

This vector is exactly the sixth column of H. Therefore, the decoder identifies that the sixth bit is erroneous and flips it back:

\[
(0,1,1,0,0,0,1)
\longrightarrow
(0,1,1,0,0,1,1)
\]

### 10.5. Syndrome interpretation table

With the chosen matrix H, the syndrome of a single error at position j equals column j:

| Flipped bit position | Syndrome |
|---:|---|
| 1 | (1, 0, 0) |
| 2 | (0, 1, 0) |
| 3 | (1, 1, 0) |
| 4 | (0, 0, 1) |
| 5 | (1, 0, 1) |
| 6 | (0, 1, 1) |
| 7 | (1, 1, 1) |

Syndrome (0,0,0) means all parity checks are satisfied. Under the assumption of at most one error, a nonzero syndrome uniquely identifies the erroneous bit position.

If multiple errors occur, the syndrome can still be nonzero yet match the syndrome of a single error. Then a single-error decoder may miscorrect. One must not interpret the single-syndrome table as always identifying the exact position when the number of errors is unbounded.

For example, if two bits at positions 1 and 2 are both flipped, the syndrome is the modulo-2 sum of column 1 and column 2:

\[
(1,0,0)^T+(0,1,0)^T=(1,1,0)^T
\]

This is precisely the third column. A single-error-only decoder may flip the third bit as well and produce a different valid codeword. Therefore, the single-error-correction mode of Hamming (7,4) is not guaranteed to handle two simultaneous errors properly.

## 11. Bit errors and erasures

Bit errors and erasures differ in whether the receiver knows which positions are affected:

- With a **bit error**, the receiver has a symbol but that symbol may be wrong; the error position is usually unknown.
- With an **erasure**, the receiver knows the exact position of the unreadable symbol, but does not know its original value.

Knowing the lost position makes recovery easier than having to find both the position and the value.

### 11.1. Erasure correction

A code with minimum distance d can reliably correct up to:

\[
\boxed{d-1\text{ erasures}}
\]

Reason: if two distinct codewords agreed on all non-erased positions, they could only differ at the erased positions. If at most d−1 positions are erased, the distance between those two codewords could not reach d, contradicting the definition of \(d_{\min}\).

### 11.2. Combined errors and erasures

If there are e substitution errors at unknown positions and s erasures at known positions, a sufficient condition for unique recovery is:

\[
\boxed{2e+s<d_{\min}}
\]

An error at an unknown position consumes two units of distance in the guarantee condition, whereas an erasure at a known position consumes one unit.

For example, a code with \(d_{\min}=5\) can:

- Correct up to 2 errors at unknown positions.
- Correct up to 4 erasures.
- Correct 1 error and 2 erasures because \(2(1)+2=4<5\).

The condition above is a general guarantee; a specific code may handle some additional special error patterns beyond this limit.

## 12. Code rate and the trade-off between data and redundancy

Error-correcting codes add redundant information to create distance between codewords. This redundancy increases reliability but also increases the number of bits that must be transmitted or stored.

For a binary block code with n code bits and k information bits:

\[
\boxed{R=\frac{k}{n}}
\]

is called the **code rate**. The number of redundant bits is \(n-k\).

Example:

- The triple repetition code has \(k=1,n=3\), so \(R=1/3\).
- The Hamming (7,4) code has \(k=4,n=7\), so \(R=4/7\).

The higher the code rate, the larger the proportion of useful bits, yet for the same code length, increasing the minimum distance typically requires reducing the number of codewords or increasing the number of redundant bits.

### 12.1. Hamming bound

For a binary code with M codewords of length n and t-error-correcting capability, spheres of radius t around codewords must be disjoint. Each sphere contains:

\[
V_2(n,t)=\sum_{i=0}^{t}\binom ni
\]

strings, because to form a string at distance exactly i from the center, we choose i positions out of n positions.

The space of all binary strings of length n has \(2^n\) elements. Since the spheres do not intersect:

\[
\boxed{
M\sum_{i=0}^{t}\binom ni\leq2^n
}
\]

For a linear code of dimension k, \(M=2^k\), so:

\[
\boxed{
\sum_{i=0}^{t}\binom ni\leq2^{n-k}
}
\]

This is the **Hamming bound** (sphere-packing bound). It states that a t-error-correcting code needs enough space to pack disjoint decoding regions.

### 12.2. Singleton bound

For a q-ary code with M codewords, length n, and minimum distance d, we have:

\[
\boxed{M\leq q^{n-d+1}}
\]

For a q-ary linear code of dimension k, \(M=q^k\), so:

\[
\boxed{d\leq n-k+1}
\]

This is the Singleton bound. It expresses a fundamental trade-off among length, number of information symbols, and minimum distance.

### 12.3. Not every code achieves the bounds

The Hamming and Singleton bounds are upper bounds, not formulas that automatically generate a code achieving the bound. Practical code design must also consider:

- Fast encoding and decoding capability.
- Common channel error types.
- Processing latency.
- Permissible number of redundant bits.
- Capability to detect errors beyond the correction threshold.

## 13. Comprehensive example: choosing a code for a channel

Suppose a sensor sends a status bit over a channel capable of flipping bits. We consider two options.

### 13.1. Using a single parity bit

If sending one data bit together with one parity bit, the code can detect a single error but cannot correct it. When an error is detected, the system can request retransmission.

### 13.2. Using a triple repetition code

If sending 0 as 000 and 1 as 111, the code can correct one bit error by majority decoding. The system does not need retransmission when one bit is flipped.

### 13.3. Comparison

| Criterion | Parity code for 1 data bit | Triple repetition code |
|---|---:|---:|
| Transmitted bits | 2 | 3 |
| Information bits | 1 | 1 |
| Code rate | \(1/2\) | \(1/3\) |
| Minimum distance | 2 | 3 |
| Guaranteed detection | 1 error | 2 errors |
| Guaranteed correction | 0 errors | 1 error |

If retransmission cost is low, a parity code may be suitable. If retransmission latency is high and automatic correction of a single error is needed, a repetition code can be useful despite costing extra bits. In practical systems, stronger codes such as Hamming codes or modern codes generally achieve better efficiency than simple repetition codes.

## 14. Procedure for analyzing a code

When provided with a set of codewords or a check matrix, analyze by these steps:

1. **Identify the alphabet and length.** Check whether all codewords have the same length n.
2. **List or describe the code set.** Determine the number of codewords and, if linear, the dimension k.
3. **Compute distances.** Compute Hamming distances between pairs of codewords or find the minimum Hamming weight of nonzero codewords.
4. **Determine the detection threshold.** Use \(d_{\min}-1\).
5. **Determine the correction threshold.** Use \(\lfloor(d_{\min}-1)/2\rfloor\).
6. **Describe the decoder.** Choose validity check, nearest neighbor, or syndrome depending on the code.
7. **Check limits.** Consider errors beyond threshold, multiple simultaneous errors, and erasures.
8. **Evaluate cost.** Compute the number of redundant bits and the code rate.
9. **Interpret in context.** Determine whether the system needs detection for retransmission or in-place self-correction.

## 15. Common mistakes

**Comparing two strings of different lengths.** Basic Hamming distance is defined only for strings of the same length over the same alphabet.

**Using Hamming distance for insertion or deletion errors.** Hamming distance assumes corresponding positions are aligned. If the channel can insert or delete symbols changing string length, a different model such as edit distance (Levenshtein) or codes designed specifically for synchronization errors is needed.

**Counting 1 bits instead of differing positions.** The Hamming weight of a string is the number of 1 bits; the distance between two strings is the number of positions where they differ. Only by taking XOR and then counting 1 bits do we convert from distance to weight.

**Confusing minimum distance with code length.** \(d_{\min}\) is the smallest distance between two distinct codewords, not the number of bits in a codeword.

**Saying a code with d_min = d corrects d−1 errors.** The code detects up to d−1 errors; the guaranteed correctable errors are \(\lfloor(d-1)/2\rfloor\).

**Thinking all errors beyond threshold go undetected.** Exceeding the threshold only means detection of every error pattern is no longer guaranteed. Many patterns can still be detected.

**Assuming nearest-neighbor decoding is always right.** The correctness guarantee holds only when the number of errors lies within the correctable radius. Outside that region, the decoder may pick the wrong codeword.

**Confusing erasures with substitution errors.** For erasures, the lost position is known; for substitution errors, the position is usually unknown. Therefore the erasure threshold is higher than the unknown-position error threshold.

**Using a single-error syndrome to correct multiple errors.** The syndrome of multiple errors can coincide with the syndrome of a single error. A single-error decoder may then miscorrect.

**Thinking parity codes can correct errors.** Single parity only detects errors with an odd number of flipped bits; it does not locate the position to correct.

**Omitting redundant bits when computing code rate.** Code rate is the number of information bits divided by total code bits, not information bits divided by redundant bits.

**Viewing the Hamming bound as a specific code.** It is a necessary condition on packing decoding spheres, not a code-generation algorithm.

## 16. Self-check exercises

### Exercise 1: Computing Hamming distance

Compute the distance between:

\[
x=110101,\qquad y=100001
\]

**Answer:** The two strings differ at the second and fourth positions, so \(d_H(x,y)=2\).

### Exercise 2: Hamming weight

Compute the Hamming weight of 10101100.

**Answer:** There are four 1 bits, so \(w_H=4\).

### Exercise 3: Finding minimum distance

Given code \(C=\{0000,0011,1100,1111\}\). Find \(d_{\min}\).

**Answer:** The smallest distance between codeword pairs is 2, so \(d_{\min}=2\).

### Exercise 4: Detection capability

A code has \(d_{\min}=4\). Up to how many errors is the code guaranteed to detect?

**Answer:** \(4-1=3\) errors.

### Exercise 5: Correction capability

A code has \(d_{\min}=7\). Up to how many bit errors is the code guaranteed to correct?

**Answer:**

\[
\left\lfloor\frac{7-1}{2}\right\rfloor=3
\]

### Exercise 6: Repetition code

What is the minimum distance of code \(C=\{000,111\}\) and how many errors can it correct?

**Answer:** \(d_{\min}=3\), guaranteed to correct one bit error.

### Exercise 7: Parity code

Why can a single parity code not detect every pattern with two flipped bits?

**Answer:** Two bit flips change the parity twice, so the even/odd sum returns to its original parity.

### Exercise 8: Erasures

A code has \(d_{\min}=5\). Up to how many erasures at known positions can it correct?

**Answer:** Up to \(5-1=4\) erasures.

### Exercise 9: Combined errors

A code has \(d_{\min}=6\). Can it guarantee correcting 1 error at an unknown position and 3 erasures?

**Answer:** Yes, because \(2(1)+3=5<6\).

### Exercise 10: Syndrome

With the Hamming (7,4) matrix in the lesson, what is the syndrome of a single error at position 6?

**Answer:** Equal to the sixth column of H:

\[
s=(0,1,1)^T
\]

### Exercise 11: Code rate

A block code uses 8 bits to transmit 5 information bits. Compute the code rate and number of redundant bits.

**Answer:**

\[
R=\frac58=0.625,\qquad n-k=8-5=3
\]

### Exercise 12: Nearest-neighbor decoding

With code \(C=\{000,111\}\), 101 is received. Which codeword is closest?

**Answer:** \(d_H(101,111)=1\), while \(d_H(101,000)=2\), so nearest-neighbor decoding gives 111.

### Exercise 13: Error-correction limit

A code has \(d_{\min}=3\). Why can a decoder not guarantee correcting every two-error pattern?

**Answer:** Correction radius t = 1. Requiring correction of two errors means spheres of radius 2 around codewords at distance 3 can intersect; a received string can match two distinct codewords.

### Exercise 14: Syndrome interpretation

For Hamming (7,4), if the syndrome is nonzero and matches the third column, what can be concluded?

**Answer:** Under the assumption of at most one bit error, the third bit was flipped. If multiple errors occurred, that syndrome alone is not enough to conclude only the third bit was erroneous.

## Conclusion

Hamming distance counts the number of differing positions between two strings of the same length. For a code with minimum distance d, the code is guaranteed to detect up to d−1 errors and guaranteed to correct up to \(\lfloor(d-1)/2\rfloor\) errors. Hamming sphere geometry explains why decoding regions must be disjoint; parity codes, repetition codes, and Hamming codes illustrate different levels of redundancy and recovery capability. Syndromes help check linear codewords and locate single errors when assumptions hold. When designing or evaluating codes, one must balance distance, code rate, transmission cost, and the types of errors the system needs to tolerate.
