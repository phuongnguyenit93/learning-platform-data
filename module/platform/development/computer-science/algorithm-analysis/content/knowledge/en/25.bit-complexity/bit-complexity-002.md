# Addition, comparison, and bit shifts on multi-word integers

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Bit Complexity** chapter. When working with integers larger than one machine word, addition, comparison, and bit shifts do not necessarily have constant cost anymore. A large integer is represented by multiple words (limbs), and the algorithm must process multiple parts of that representation.

We will distinguish two ways of measuring:

- **Bit model:** counts operations on individual bits of the representation.
- **Word-RAM model:** assumes a machine word is w bits wide and operations on one word cost O(1); a large integer consists of multiple words so the cost depends on the number of words.

Let B be the number of significant bits of the integer, w be the number of bits in a machine word, and:

\[
L=\left\lceil\frac{B}{w}\right\rceil
\]

be the number of limbs needed to store that number in a dense representation. For multi-word integers, addition and comparison typically require O(L) word operations in the worst case. Left shifting may require more than L words if the result is expanded to hold the new bits.

The key point is to state clearly the bit size of operands, machine word width, representation, and overflow rules. Writing a large-integer operation as O(1) simply because the CPU has a single-word add instruction is inaccurate.

## 1. Representing Integers with Multiple Machine Words

A machine word holds w bits and can represent an unsigned integer in the range:

\[
0\leq x\leq 2^w-1
\]

Set the base:

\[
\beta=2^w
\]

A non-negative integer X is represented as limbs:

\[
X=x_0+x_1\beta+x_2\beta^2+\cdots+x_{L-1}\beta^{L-1}
\]

with:

\[
0\leq x_i<\beta
\]

We usually store them in little-endian order: limb x₀ holds the lowest w bits, limb x₁ holds the next w bits, and so on.

### 1.1. Representation Example

Suppose w = 4, then each limb holds one hexadecimal digit and \(\beta=16\).

The number X = 0x2A7F is stored as:

| Limb index | Value | Role |
|---:|---:|---|
| 0 | 0xF | Lowest 4 bits |
| 1 | 0x7 | Next 4 bits |
| 2 | 0xA | Next 4 bits |
| 3 | 0x2 | Highest 4 bits |

The little-endian representation is:

~~~text
limbs = [0xF, 0x7, 0xA, 0x2]
~~~

The number of significant bits is B = 14, yet L = 4 limbs are needed because each limb has 4 bits.

### 1.2. Normalizing the Representation

For variable-length unsigned integers, the canonical representation typically does not retain leading zero limbs at the high end. For example, 0x002A is normalized to 0x2A.

The actual number of limbs is:

\[
L=\left\lceil\frac{B}{w}\right\rceil
\]

where B is the bit-length after normalization. The case of 0 usually has a special representation, such as a single 0 limb or an empty limb array; the convention must be consistent in the implementation.

Normalization helps length comparison and avoids redundant allocations. If a representation allows leading zeros, the comparison algorithm must skip them or use the normalized length before comparing.

### 1.3. Two Cost Levels

If an operation processes bit by bit, the number of operations can be proportional to B. If it processes w-bit limbs using machine-word operations, the number of operations is usually proportional to L.

Since:

\[
L=\left\lceil\frac{B}{w}\right\rceil
\]

when w is treated as a constant, O(L) and O(B) differ only by a constant factor. However, when w is a parameter of the model or grows with problem size, both B and w should be kept in the expression.

### 1.4. Signed Integers

Signed integers can use sign-magnitude, two's complement, or a dedicated internal format. Addition and comparison rules must follow that representation.

In this lesson, basic limb algorithms first use unsigned integers. For signed numbers, one must handle the sign, sign extension, and overflow according to the data type's convention. Do not take unsigned pseudocode and apply it as-is to negative numbers without adjustment.

## 2. Adding Two Multi-Word Integers

Suppose two unsigned integers A and B have at most L limbs. We add from the lowest limb to the highest limb, carrying the carry to the next position.

At each position i:

\[
s_i=a_i+b_i+c_i
\]

where \(c_i\in\{0,1\}\) is the carry-in. The limb result is:

\[
r_i=s_i\bmod\beta
\]

and the carry-out is:

\[
c_{i+1}=\left\lfloor\frac{s_i}{\beta}\right\rfloor
\]

Because each operand limb is smaller than \(\beta\), the sum \(s_i\) is smaller than \(2\beta\), so the carry-out can only be 0 or 1.

### 2.1. Limb-by-Limb Addition Pseudocode

~~~text
ADD-MULTIWORD(A, B):
    L = max(length(A), length(B))
    carry = 0
    R = new array of L limbs

    for i = 0 to L - 1:
        ai = A[i] if i < length(A) else 0
        bi = B[i] if i < length(B) else 0

        s = ai + bi + carry
        R[i] = s mod beta
        carry = floor(s / beta)

    if carry != 0:
        append carry to R

    return normalize(R)
~~~

In word-RAM, adding two limbs and checking the carry are assumed to cost O(1). The intermediate value s may require w+1 bits; implementations usually use a sufficiently wide intermediate type or the carry flag provided by the CPU add instruction. The loop runs L times, therefore:

\[
T_{\mathrm{add}}(L)=O(L)
=O\left(\left\lceil\frac Bw\right\rceil\right)
\]

If measured in bits and B bits must be processed, the complexity is O(B).

### 2.2. Example of Carry Propagating Across Multiple Limbs

Use base \(\beta=16\), i.e., w = 4 bits. Consider:

\[
\texttt{0xFFF}+\texttt{0x001}=\texttt{0x1000}
\]

Little-endian representation:

~~~text
A = [0xF, 0xF, 0xF]
B = [0x1, 0x0, 0x0]
~~~

Step by step:

| Limb i | A[i] | B[i] | Carry in | Sum | Limb result | Carry out |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | F | 1 | 0 | 16 | 0 | 1 |
| 1 | F | 0 | 1 | 16 | 0 | 1 |
| 2 | F | 0 | 1 | 16 | 0 | 1 |
| 3 | 0 | 0 | 1 | 1 | 1 | 0 |

Little-endian result:

~~~text
R = [0x0, 0x0, 0x0, 0x1]
~~~

The carry propagates across multiple limbs. This is why large-integer addition can require processing the entire representation, even when each individual limb addition is constant-time.

### 2.3. Lower Bound in Dense Representation

If the result is materialized into a new limb array, the algorithm must write the limbs of the result. With L output limbs, writing the result alone requires Ω(L) word operations in a model where each limb write costs a constant amount.

Therefore, with a dense representation and explicit output, adding two L-limb numbers has worst-case cost:

\[
\boxed{T_{\mathrm{add}}(L)=\Theta(L)}
\]

An in-place implementation can avoid allocating a new array, but the carry can still propagate across every limb. Sparse representations, copy-on-write, or lazy expression storage can have different costs; the upper bound under consideration assumes integers are stored and returned as dense limbs.

### 2.4. Adding Numbers of Different Lengths

If A has L_A limbs and B has L_B limbs, the algorithm processes:

\[
L=\max(L_A,L_B)
\]

Missing limbs are treated as 0. The result may need L+1 limbs if the final carry equals 1.

Therefore, the complexity is O(max(L_A,L_B)) word operations and the output memory is at most O(max(L_A,L_B)+1) limbs.

## 3. Comparing Two Multi-Word Integers

Comparing unsigned integers A and B can start with the normalized representation length.

If A has more limbs than B, then A is greater than B. If the number of limbs is equal, we compare from the highest limb down to the lowest limb. The first differing limb determines the result.

### 3.1. Comparison Pseudocode

~~~text
COMPARE-MULTIWORD(A, B):
    normalize A and B

    if length(A) < length(B):
        return LESS
    if length(A) > length(B):
        return GREATER

    for i = length(A) - 1 downto 0:
        if A[i] < B[i]:
            return LESS
        if A[i] > B[i]:
            return GREATER

    return EQUAL
~~~

If both numbers have the same L limbs, the loop performs at most L limb comparisons:

\[
T_{\mathrm{compare}}(L)=O(L)
\]

In the worst case, the two numbers are equal or differ only in the lowest limb, so the algorithm must check all L limbs. With a dense representation without extra metadata, the worst-case bound is:

\[
\boxed{T_{\mathrm{compare}}(L)=\Theta(L)}
\]

### 3.2. Example of Comparing from the High Limb

With w = 8, consider:

~~~text
A = 0x12F = [0x2F, 0x01]
B = 0x12E = [0x2E, 0x01]
~~~

The highest limbs are both 0x01, so no conclusion can be drawn yet. Compare the low limb:

\[
\texttt{0x2F}>\texttt{0x2E}
\]

which implies A > B.

If the highest limbs already differ, the algorithm can finish immediately after one limb comparison. Therefore, the best case can be O(1), yet the worst case remains O(L).

### 3.3. Why Compare from the High Limb?

In positional representation, the limb at a high position has weight \(\beta^i\), which is greater than the sum of all possible contributions from lower limbs. Once the highest differing limb is found, lower limbs cannot reverse the order.

Comparing from the low limb upward would be incorrect if stopping at the first difference. For example, 0x10 and 0x0F have low limbs 0 and F respectively, yet 0x10 is still larger because the high limb differs.

### 3.4. Comparing Signed Numbers

For signed numbers, one must first inspect the sign according to the representation. If one number is negative and the other is non-negative, the result is determined immediately. If they have the same sign, compare the value part according to the rules of the chosen representation.

With fixed-width two's complement of equal width, signed comparison must interpret the sign bit correctly. If two numbers have different widths, one must sign-extend to the same width before applying the corresponding comparison. Some libraries use sign-magnitude representation, in which case comparing negative numbers requires reversing the magnitude comparison.

## 4. Bit Shifts on Multi-Word Integers

Bit shifting moves bits to the left or right. For multi-limb integers, the shift count can consist of two parts:

\[
k=qw+r,\qquad 0\leq r<w
\]

Where:
- q is the number of whole limbs shifted.
- r is the number of bits shifted within a limb.

Splitting q and r allows handling multi-word shifts without performing k single-bit shifts.

### 4.1. Left Shift

For an unsigned integer A, shifting left by k bits is equivalent to multiplying by \(2^k\):

\[
A\ll k=A\cdot2^k
\]

If the result has variable length, the new bits can increase the number of limbs. In little-endian representation, q low limbs are padded with 0. The r-bit shift is combined across adjacent limbs.

General pseudocode for a left shift creating a new result:

~~~text
SHIFT-LEFT(A, k):
    q = k div w
    r = k mod w
    R = zero-filled output array

    for i = 0 to length(A) - 1:
        R[i + q] |= (A[i] << r) mod beta

        if r != 0:
            R[i + q + 1] |= A[i] >> (w - r)

    return normalize(R)
~~~

The pseudocode assumes intermediate ORs and shifts are executed on a word region wide enough not to lose bits that need to transfer to the next limb. In actual implementation, one must allocate sufficient length and handle the r = 0 case separately to avoid shifting by exactly w bits with unintended language semantics.

If A has L limbs and the dense result needs L_out limbs, time and memory are O(L_out). For a positive B-bit number shifted left by k bits, the maximum result length is approximately B+k bits:

\[
L_{\mathrm{out}}
\leq
\left\lceil\frac{B+k}{w}\right\rceil
\]

Therefore, left shifting on variable-length integers can cost O(ceil((B+k)/w)) word operations, not merely O(L) when k is very large.

### 4.2. Example of Left Shift Across a Limb Boundary

Suppose w = 8 and A = 0x03AB. Stored little-endian:

~~~text
A = [0xAB, 0x03]
~~~

Shift left by 4 bits:

\[
\texttt{0x03AB}\ll4=\texttt{0x3AB0}
\]

Result:

~~~text
R = [0xB0, 0x3A]
~~~

The high four bits of the low limb are transferred to the low part of the high limb. One cannot simply shift each limb independently and discard overflow bits; the bits crossing the boundary must be combined.

### 4.3. Logical Right Shift

Logical right shift by k bits on an unsigned number is equivalent to dividing by \(2^k\) and taking the integer quotient:

\[
A\gg k=\left\lfloor\frac{A}{2^k}\right\rfloor
\]

In little-endian representation, q low limbs are discarded. If r is non-zero, the low bits of the higher limb are combined into the high bits of the lower limb.

Pseudocode:

~~~text
SHIFT-RIGHT-LOGICAL(A, k):
    q = k div w
    r = k mod w
    if q >= length(A):
        return 0

    R = new array of length(A) - q

    for i = 0 to length(R) - 1:
        R[i] = A[i + q] >> r

        if r != 0 and i + q + 1 < length(A):
            R[i] |= A[i + q + 1] << (w - r)

        R[i] = R[i] mod beta

    return normalize(R)
~~~

If k is greater than or equal to the bit-length of A, the unsigned result is 0. With dense representation, when L_out limbs remain in the result, the cost is O(L_out) word operations; when k is smaller than w, L_out usually equals L so the cost is O(L).

### 4.4. Arithmetic Right Shift

For two's complement signed numbers, arithmetic right shift preserves the sign bit in the newly opened positions. For negative numbers, this operation usually corresponds to division with rounding according to the language or architecture rules; rounding rules may differ across environments.

Do not replace arithmetic right shift with logical right shift on negative numbers. Logical right shift inserts 0 bits, whereas arithmetic right shift inserts copies of the sign bit. Both require handling limb boundaries and sign-extension conventions.

## 5. Complexity in the Bit Model and Word-RAM Model

Let B be the number of bits of the largest operand, w be the machine word width, and L = ceil(B/w).

| Operation | Bit model | Word-RAM, w-bit word |
|---|---:|---:|
| Add two B-bit numbers | O(B) | O(L) |
| Compare two B-bit numbers | O(B) worst-case | O(L) worst-case |
| Right shift, B' bits remaining | O(B') to build dense result | O(ceil(B'/w)) |
| Left shift by k bits, B'-bit result | O(B') to build dense result | O(ceil(B'/w)) |
| Store a B-bit number | O(B) bits | O(L) words |

In the table, shift costs are measured by the materialized output length. If only creating a view or storing an offset without copying limbs, the cost can be lower at view creation time but shifts to subsequent read operations.

### 5.1. Example of Limb Count

Suppose B = 4096 bits and w = 64 bits. Then:

\[
L=\left\lceil\frac{4096}{64}\right\rceil=64
\]

Adding two 4096-bit numbers needs to process at most 64 limb pairs and the final carry. A worst-case comparison can also inspect 64 limbs.

If the entire 4096-bit number were treated as a single value with constant-time addition, we would underestimate the cost in the word-RAM model.

### 5.2. When w Is Constant and When w Grows

If w = 32 or 64 is fixed, then L = Θ(B). Thus O(L) is asymptotically equivalent to O(B), but the word-RAM model explicitly gives the number of machine-word operations.

In theoretical word-RAM models, w is sometimes chosen to depend on n, for example large enough to hold the address of a memory cell. In that case, one must retain the expression O(ceil(B/w)) instead of simplifying it to O(B).

### 5.3. Multi-Word Integers in Programs

Languages typically have fixed machine integer types, whereas arbitrary-precision integer libraries store numbers using multiple limbs. An addition in source code may look like a single operator:

~~~text
z = x + y
~~~

But if x and y are thousands of bits long, the library must loop over the limbs, propagate carries, and build the result representation. The complexity depends on the bit-length, not the number of lines of source code.

### 5.4. Allocation and Copying Costs

O(L) analysis usually includes writing L result limbs, yet may omit allocation constants. In benchmarks, allocating new arrays, reusing buffers, and copy-on-write can make actual running times differ significantly despite the same asymptotic order.

If an in-place operation modifies an operand, it can save allocations, but must ensure the processing order does not overwrite unread data, especially for left and right shifts.
## 6. Fixed Width, Arbitrary-Precision Integers, and Overflow

The same addition or shift expression can have different semantics depending on the integer type.

### 6.1. Fixed-Width Integers

For a W-bit unsigned integer type, the addition result typically keeps the low W bits:

\[
R=(A+B)\bmod 2^W
\]

The carry beyond the highest bit is discarded or reported via a status flag, depending on the architecture and language.

Example with W = 8:

\[
255+1\equiv0\pmod{256}
\]

This is modular addition, not arbitrary-precision integer addition yielding 256.

### 6.2. Variable-Length Integers

With arbitrary-precision libraries, the result is expanded as needed:

\[
255+1=256
\]

If the representation uses 8-bit limbs, 255 needs one limb while 256 needs two limbs. Addition must allocate or expand the result region to hold the final carry.

Therefore, when analyzing addition, one must state clearly:
- Whether the type is fixed-width or variable-length.
- Whether the final carry is kept or discarded.
- Whether a new result is created or modified in place.
- Whether allocation and normalization costs are included.

### 6.3. Signed Numbers and Two's Complement

In W-bit two's complement representation, negative numbers are encoded modulo \(2^W\). Adding two signed numbers still uses the same bit adder circuit as unsigned numbers; interpreting the result and detecting signed overflow are separate parts.

Signed overflow occurs when the mathematical result lies outside the signed representable range. For example, with W = 8, the two's complement range is from −128 to 127; adding 100 + 60 yields the bit pattern 160, which is interpreted as −96 if only 8 bits are kept. This is signed overflow.

Do not confuse unsigned carry with signed overflow. These two flags answer two different questions.

### 6.4. Fixed-Width Bit Shifts

With a W-bit type, left shifting usually keeps the low W bits or follows language-specific rules. Bits exceeding the width may be discarded. Logical right shift inserts 0; arithmetic right shift inserts the sign bit.

Some languages specify special or undefined behavior when the shift count is greater than or equal to the type width. Therefore, real code must validate the shift count and follow the language specification.

## 7. Correctness Invariants for Limb Operations

Complexity is only meaningful when the operation returns the correct result. Pseudocode can be proved using loop invariants.

### 7.1. Invariant of Addition

After processing limbs 0 through i−1, let:

\[
A_{<i}=\sum_{j=0}^{i-1}a_j\beta^j,\qquad
B_{<i}=\sum_{j=0}^{i-1}b_j\beta^j
\]

and:

\[
R_{<i}=\sum_{j=0}^{i-1}r_j\beta^j
\]

The invariant is:

\[
A_{<i}+B_{<i}=R_{<i}+c_i\beta^i
\]

Where c_i is the carry-in to limb i. Initially i = 0, both sides equal 0. At step i, the division:

\[
a_i+b_i+c_i=r_i+\beta c_{i+1}
\]

preserves the equality when extended to the next limb. Once all L limbs are processed, if a carry remains, append the carry as the new highest limb. Hence the result accurately represents the sum A+B.

### 7.2. Invariant of Comparison

When scanning from the highest limb downward, before examining limb i, all limbs with index greater than i are already equal. If limb i differs, the weight \(\beta^i\) of that difference is larger than the total value that can be formed by all lower limbs:

\[
\sum_{j=0}^{i-1}(\beta-1)\beta^j
=\beta^i-1
\]

Therefore, the comparison sign at limb i determines the order of the entire two numbers. If all limbs are equal, the two numbers are equal.

### 7.3. Invariant of Shifting

With a left shift of k = qw+r bits, each input bit at position p must appear at position p+k in the result, if the operation is on variable-length integers. Splitting q and r ensures:
- q shifts the limb position.
- r shifts the position within a limb.
- Bits crossing the boundary are transferred to the next limb.

When checking code, one must ensure bits crossing a limb are not dropped, writes do not go out of the allocated bounds, and bits are not lost when combining shifted parts.

### 7.4. Allocation and Traversal Order for In-Place Shifts

For left shifts, data moves toward higher limbs. If modifying in place, one should traverse from high limb to low limb so as not to overwrite unread low limbs. For right shifts, one should traverse from low limb to high limb because data shifts toward lower positions.

When creating a new result, left shift needs to allocate enough space for q zero limbs at the low end, the shifted limbs, and the highest carry part. A safe allocation bound is length(A) + q + 1 limbs before normalization. Intermediate shifts must use types wide enough to hold bits exceeding the current limb.

## 8. Lower Bounds and Memory for Multi-Limb Operations

In dense representation, an operation's cost is typically tied to the number of limbs that must be read or written.

### 8.1. Addition

If an explicit L-limb result must be created, Ω(L) limbs must be written. Thus addition has an Ω(L) lower bound in the dense-output model. The limb-by-limb addition algorithm achieves O(L), giving a complexity of Θ(L).

### 8.2. Comparison

In the case where two numbers are equal, the algorithm cannot conclude equality before inspecting the entire representation, unless there is trusted metadata such as a stored hash or shared structure capable of proving equality. With ordinary limb representations, the worst case requires Ω(L) checks and the limb-scanning algorithm achieves O(L).

If the two numbers differ at the highest limb, comparison can terminate early. This is the difference between best-case and worst-case.

### 8.3. Shifting

Right shift producing a dense result with L_out limbs requires writing O(L_out) machine words. Left shift can expand the result:

\[
L_{\mathrm{out}}
=O\left(\left\lceil\frac{B+k}{w}\right\rceil\right)
\]

for a B-bit positive number shifted left by k bits. If the representation supports offsets or virtual zero regions, the view creation cost can be smaller, but reading the result and converting to a dense representation may pay the cost later.

### 8.4. Auxiliary Memory

If the result is constructed in a new array:
- Addition needs O(L+1) limbs.
- Comparison needs only O(1) auxiliary variables, excluding memory storing the operands.
- Right shift needs O(L_out) limbs if creating a copy.
- Left shift needs O(L_out) limbs, which can be larger than L due to length growth.

If modified in place, auxiliary memory can be O(1), yet still needs to store carries or intermediate bits. For in-place shifts, traversal order must avoid overwriting limbs still needing to be read:
- Left shifts usually traverse from high limb to low limb.
- Right shifts usually traverse from low limb to high limb.

### 8.5. Cost Summary

| Operation | Word-RAM time | Auxiliary memory when creating a new result |
|---|---:|---:|
| Add L limbs | Θ(L) worst-case | O(L) |
| Compare L limbs | O(L) worst-case | O(1) |
| Right shift leaving L_out limbs | O(L_out) | O(L_out) |
| Left shift creating L_out limbs | O(L_out) | O(L_out) |

These results assume each operation on a single limb costs O(1), dense representation, and no special compression structures.
## 9. Applications in Algorithms and Big-Integer Libraries

Multi-limb operations appear across many components of software systems.

### 9.1. Large Counters and Accumulators

A counter can exceed the range of machine integer types if it runs long enough or aggregates data from many sources. Arbitrary-precision integer libraries expand the number of limbs as needed.

If a counter has B bits, each increment by 1 usually handles carry from the low limb. In the typical case, carry can stop early; when the value has many low limbs of all 1 bits, carry propagates across many limbs. Average analysis of consecutive increments can use amortized analysis, yet the worst case of a single increment can still be O(L).

### 9.2. Large Integers in Exact Computation

Algorithms computing exact fractions, polynomials, combinatorics, or large Fibonacci numbers often operate on numbers whose bit-length grows with input size.

If bit-length grows with n, the addition cost of O(B) bits or O(ceil(B/w)) machine words must be factored into the overall analysis. A recurrence that counts additions yet treats each addition as O(1) can underestimate real running time.

### 9.3. Encoding and Binary Data Processing

Bit shifts are commonly used to:
- Extract bit fields in data formats.
- Pack bytes or words into large numbers.
- Move a bit window in decoders.
- Create masks and check flags.
- Perform multiplication or division by powers of 2.

When processing a long buffer, one must distinguish shifting a single machine word from shifting an entire multi-limb number. A CPU shift instruction shifts only one word; operating on large numbers requires coordinating multiple words.

### 9.4. Checking Input Length

If an input contains a B-bit integer, merely reading or writing the entire representation already requires processing Ω(B) bits, or Ω(ceil(B/w)) word operations if read word-by-word. This is a natural lower bound for algorithms that must consume the entire number.

## 10. Designing Benchmarks for Multi-Word Integers

Benchmarking a large-integer operation requires controlling bit-length, bit patterns, and allocation behavior.

### 10.1. Data Families for Addition

- No long carry propagation: many low limbs do not generate a carry.
- Full carry propagation: the first operand has many low limbs of all 1 bits, plus 1.
- Unequal lengths: one number has L limbs, the other is much shorter.
- Result grows by one limb: the sum exceeds the current representation limit.
- Operands with many leading zero limbs if the library allows unnormalized representations.

These cases help distinguish limbs scanned, carry propagation, and normalization overhead.

### 10.2. Data Families for Comparison

- Differing right at the highest limb.
- Differing only at the lowest limb.
- Two equal numbers.
- Different lengths.
- Same value yet representations with leading zeros if unnormalized.

Equal numbers and differences in the low limb force the algorithm to scan nearly the entire representation.

### 10.3. Data Families for Bit Shifts

Test shift counts:
- 0 bits.
- 1 bit.
- w−1 bits.
- w bits.
- w+1 bits.
- Near the length B.
- Greater than or equal to B.

Measure left shifts that expand length separately from right shifts that shorten the result. If using a fixed W-bit type, record whether overflow bits are discarded or reported.

### 10.4. Metrics to Record

- B: operand bit-length.
- w: machine word width.
- L: number of limbs.
- L_out: number of output limbs.
- Number of allocations and bytes allocated.
- Execution time and percentiles across multiple runs.
- Whether buffers are reused or new results are created.
- Whether normalization occurs after the operation.

Measuring across multiple sizes B helps verify linear time growth in L for basic operations. Avoid benchmarking only with small integers fitting in one word, as they do not exhibit multi-limb costs.

## 11. Common Mistakes

**Treating arbitrary-precision integer addition as O(1).** Single-word addition may be O(1), but a B-bit number requires processing about ceil(B/w) limbs.

**Confusing bit count B with limb count L.** L depends on both B and the word width w.

**Ignoring carry propagation.** An addition can propagate a carry across all limbs; one cannot just add words independently.

**Comparing from low limb upward and stopping early.** Higher limbs have greater weight; one must compare from high to low.

**Forgetting the final carry.** The sum may require one more limb than the longest operand.

**Ignoring output length during left shift.** Left shifting by k bits can increase the bit count to near B+k and require additional limbs.

**Shifting each limb independently.** Bits crossing limb boundaries must be combined into the next or previous limb.

**Confusing logical and arithmetic right shifts.** Arithmetic right shift must preserve the sign bit; logical right shift inserts 0.

**Failing to specify overflow semantics.** Fixed W-bit integers typically compute modulo \(2^W\); arbitrary-precision integers expand the representation.

**Ignoring leading zeros and normalization.** Unnormalized representations can break length comparisons or cause redundant work.

**Claiming a Θ(L) bound without stating the representation.** The bound depends on dense output, allocation, or available metadata; sparse representations or views can alter costs.

**Benchmarking only with small numbers.** If all operands fit in one word, benchmarks cannot measure multi-limb cost.

**Ignoring allocation overhead.** Two O(L) operations can still differ in real time due to creating new arrays, buffer reuse, or copy-on-write.

## 12. Procedure for Analyzing a Large-Integer Operation

When analyzing addition, comparison, or bit shifts:

1. **Identify B:** number of significant bits of the operands.
2. **Identify w:** machine word width in the word-RAM model.
3. **Compute L:** number of limbs needed after normalization.
4. **State the representation:** little-endian or big-endian, unsigned or signed, fixed-width or arbitrary-precision.
5. **Determine semantics:** modulo, keeping carry, signed overflow, logical or arithmetic shift.
6. **Count limb loops:** how many words does each iteration process, and is there early termination?
7. **Analyze carry or transferred bits:** across how many limbs can they propagate?
8. **Compute output length:** especially for addition with carry and left shifts.
9. **Separate time and memory:** new result, in-place, or view.
10. **State worst-case and best-case:** comparison can stop early; addition can have long carry propagation.
11. **Choose measurement model:** bit complexity or word-RAM.
12. **Check with boundary examples:** 0, multi-limb numbers, final carry, large shift counts, and negative numbers.

### 12.1. Complexity Report Template

A clear description can be written as:

- The largest operand has B bits.
- A machine word has w bits, so L = ceil(B/w) limbs.
- Addition scans each limb once, propagates carry, and may add one result limb: O(L) time and O(L) memory if creating a new result.
- Comparison scans from high limb to low limb: O(L) worst-case and O(1) auxiliary memory.
- Left shifting by k bits produces an L_out-limb result: O(L_out) time and memory.
- The bounds assume dense representation and O(1) cost per single-limb operation.

## 13. Self-Check Exercises

**Exercise 1.** An integer with B = 4096 bits is stored using 64-bit limbs. How many limbs are needed?

**Exercise 2.** With base beta, write the formula for the limb result and carry when adding two limbs with carry-in.

**Exercise 3.** Why does adding 0xFFF and 0x001 in base 16 generate a carry across multiple limbs?

**Exercise 4.** State the word-RAM complexity of adding two L-limb numbers.

**Exercise 5.** Why must comparing two multi-limb numbers start from the highest limb?

**Exercise 6.** What case forces comparison to scan all L limbs?

**Exercise 7.** How is shift count k decomposed into q and r?

**Exercise 8.** A B-bit number is left-shifted by k bits and stored in dense form. What order is the number of output limbs?

**Exercise 9.** Distinguish logical right shift from arithmetic right shift.

**Exercise 10.** For a fixed W-bit unsigned integer, what are the semantics of addition keeping the low W bits?

**Exercise 11.** Why does the Ω(L) lower bound for addition assume dense output?

**Exercise 12.** List three data cases that should be included in a large-integer comparison benchmark.

### Answer Key

1. \(L=\lceil4096/64\rceil=64\) limbs.
2. \(s_i=a_i+b_i+c_i\), \(r_i=s_i\bmod\beta\), \(c_{i+1}=\lfloor s_i/\beta\rfloor\).
3. The low limb F+1 produces result 0 and carry 1; the carry continues across all three F limbs, each producing result 0 and passing carry to a new high limb.
4. O(L) word operations; with dense output, worst-case is Θ(L).
5. A difference at a high limb has weight larger than the sum of all lower limbs; it determines the order.
6. Two numbers are equal or differ only at the lowest limb.
7. \(q=\lfloor k/w\rfloor\), \(r=k\bmod w\), with \(0\leq r<w\).
8. \(L_{\mathrm{out}}=O(\lceil(B+k)/w\rceil)\), possibly plus one limb depending on normalization and representation.
9. Logical right shift inserts 0; arithmetic right shift inserts copies of the sign bit.
10. Addition modulo \(2^W\), unless the data type or API reports overflow otherwise.
11. The result consisting of L limbs must be explicitly written; each limb write has constant cost.
12. Examples: differing at the highest limb; differing only at the lowest limb; two equal numbers; plus unequal-length and long-carry-propagation cases.

## Conclusion

Multi-word integers are represented by L = ceil(B/w) limbs, where B is the bit-length and w is the machine word width. Addition must propagate carry across limbs; comparison must scan from high limb to low limb; bit shifts must combine bits crossing word boundaries. In word-RAM, addition and comparison take O(L) worst-case time; with dense representation and explicit output, this bound is typically Θ(L). Right shift depends on the number of output limbs, while left shift can grow length as B+k.

For accurate analysis, one must clearly state bit model versus word-RAM, word width, signed versus unsigned representation, fixed versus arbitrary width, overflow rules, and how output is constructed. An operator that looks simple in source code can process hundreds or thousands of limbs; measuring in bit size accurately describes the algorithm's time and memory costs.
