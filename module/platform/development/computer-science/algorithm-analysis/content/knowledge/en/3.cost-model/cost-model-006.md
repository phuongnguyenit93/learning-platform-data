# Bit-cost model when integers have variable length

In many algorithmic problems, we often count each addition, multiplication, or comparison as a constant-cost operation. This assumption fits when values always fit in a fixed-length machine word. However, many problems process very large integers: numbers with hundreds, thousands, or millions of bits. In that case, an addition or multiplication may need to process many bits and no longer has constant cost.

The **bit-cost model** measures work by the number of bits needed to represent the data. This is an important model when analyzing arithmetic algorithms, cryptography, arbitrary-precision integers, and problems where representation length grows with the input. This lesson belongs to module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, focusing on analyzing correctness, time, and memory by input scale; the bit model helps accurately describe cost when operands are not bounded by a single machine word.

## 1. Why do we need the bit-cost model?

In the simple RAM model, certain basic operations such as reading a memory cell, adding two numbers, or comparing two values are usually treated as having constant cost. This abstraction is useful for many algorithms on arrays, trees, and graphs when each element is a fixed-length machine value.

Yet consider two integers:

- **a = 17**, which can be represented in 5 bits in unsigned binary form.
- **b** is an integer with 100,000 bits.

Both are single integers mathematically, but adding with **b** must process a vastly larger amount of data. If we keep treating every addition as the same single operation, we can underestimate the algorithm's cost.

The bit model solves this by counting operations on bits, or on digits in a fixed base. With binary representation, a **b**-bit number needs roughly **b** bit positions for storage. Arithmetic operations are analyzed according to the lengths of operands and results.

This model is particularly useful when:

- The input contains integers of arbitrary length.
- Intermediate values grow larger during computation.
- The algorithm performs many additions, multiplications, divisions, or comparisons of large numbers.
- Complexity must be evaluated with respect to input encoding size, such as in computational complexity theory.
- Required memory depends on the number of bits of values rather than the number of variables.

## 2. Bit length of an integer

### 2.1. Definition

For a positive integer **n**, the bit length of **n** in unsigned binary representation is:

\[
\ell(n)=\lfloor\log_2 n\rfloor+1,\qquad n\ge1.
\]

By convention \(\ell(0)=1\), since 0 can be represented by a single 0 bit. For signed integers, a specific representation may need an extra sign bit or use two's complement representation; these details change a constant or a small number of bits, but do not change the asymptotic order of the length.

Examples:

| Integer | Unsigned binary representation | Bit length |
|---:|---|---:|
| 1 | 1 | 1 |
| 5 | 101 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |

From the definition, a **b**-bit integer lies in the range:

\[
2^{b-1}\le n<2^b.
\]

This shows that bit length grows logarithmically with the numeric value. A number near \(10^{1000}\) needs only a few thousand bits to represent, whereas its numeric value is vastly larger than its bit count.

### 2.2. Input size is encoding length

When analyzing algorithms on large numbers, input size is usually the number of bits used to encode the values, not their arithmetic values.

For example, the input consists only of a positive integer **N** with **b** bits. We have:

\[
2^{b-1}\le N<2^b.
\]

An algorithm performing **N** loop iterations takes \(\Theta(N)\) time in terms of value **N**. Yet when expressed in terms of input size **b**, that iteration count can be as large as \(\Theta(2^b)\). Therefore, an algorithm linear in the numeric value can be an exponential algorithm in the encoding length.

This is an important distinction when evaluating scalability. One should not write "linear time in the input" without specifying whether the input is measured by element count, numeric value, or representation bit count.

### 2.3. Length of multiple numbers

If the input consists of two integers **x** and **y** of lengths **a** and **b** bits respectively, the encoding size of the pair is roughly **a + b** bits, plus sign and separator overhead if any.

If the input is a sequence of **n** integers with bit lengths \(b_1,b_2,\ldots,b_n\), the total arithmetic data size is approximately:

\[
B=\sum_{i=1}^{n}b_i.
\]

In the case where every number has at most **b** bits, we have the upper bound \(B=O(nb)\). When numbers have very different lengths, using a single shared parameter **b** can obscure the actual cost; total bit length is a more accurate description.

## 3. Unit-cost model vs. bit-cost model

These two models answer different questions.

| Aspect | Unit-cost model | Bit-cost model |
|---|---|---|
| Measurement unit | Primitive operation | Operations on bits or digits |
| Adding two integers | Usually treated as \(O(1)\) | Depends on operand lengths |
| Multiplying two integers | Usually treated as \(O(1)\) | Depends on multiplication algorithm and lengths |
| Very large integers | Can be treated as a single value | Must count representation bits |
| Suitable when | Values fit in a fixed machine word | Number length can grow with input |

The unit-cost model is not wrong when its assumptions fit. For instance, on an architecture with 64-bit machine words, adding two 64-bit integers can be carried out with a fixed number of machine instructions. However, adding two numbers with thousands of bits must be broken into multiple operations on machine words or smaller digits.

The bit model makes this assumption explicit. When integers have variable length, we do not count one large addition as one operation; we count the work needed to process all bits.

## 4. Cost of basic operations

Assume numbers are represented in base 2 and each bit is processed in a constant number of operations. The bounds below describe basic arithmetic algorithms; big-integer libraries may use faster algorithms when operands are long enough.

### 4.1. Comparing two numbers

To compare two non-negative integers:

1. Compare bit lengths.
2. If lengths differ, the number with more bits has the larger value.
3. If lengths are equal, compare bits from most significant to least significant until a differing position is encountered.

For two numbers of at most **b** bits, worst-case time is \(O(b)\), because all bits may have to be inspected. If representations are normalized and lengths differ, comparing lengths can be very fast; however, the general bound remains \(O(b)\) when accounting for checking the representation.

### 4.2. Adding two numbers

Consider column-by-column binary addition:

~~~text
carry = 0
for i = 0 to max_length - 1:
    total = bit_a[i] + bit_b[i] + carry
    result[i] = total mod 2
    carry = floor(total / 2)
if carry != 0:
    append carry
~~~

Each bit position requires a constant number of operations: reading two bits, adding the carry bit, writing the result bit, and updating the carry bit. For two numbers of at most **b** bits, we have:

\[
T_{\text{add}}(b)=O(b).
\]

The result may need **b + 1** bits. For example, adding two numbers of the form \(2^b-1\) can produce \(2^{b+1}-2\), needing **b + 1** bits.

For two operands of lengths **a** and **b**, basic addition costs \(O(\max(a,b))\), because it must traverse the length of the longer operand and handle the remaining carry.

### 4.3. Subtracting two numbers

Binary subtraction proceeds similarly to addition, using a borrow bit. For two non-negative numbers of at most **b** bits, basic subtraction takes \(O(b)\) time and \(O(b)\) auxiliary memory if creating a new result; if implemented in-place and representation permits, auxiliary memory can be lower.

One must specify conditions ensuring a non-negative result or rules for representing negative numbers. If subtraction is used to compute the magnitude of the difference between two numbers, the program must handle operand order and sign consistently.

### 4.4. Multiplying two numbers

Schoolbook multiplication multiplies each digit of the first number by each digit of the second number, then adds the shifted partial products.

If both operands have **b** bits, there are roughly \(b^2\) bit pairs to process. Thus:

\[
T_{\text{mul}}(b)=O(b^2)
\]

for the basic multiplication algorithm. If the two operands have lengths **a** and **b**, the corresponding bound is \(O(ab)\).

The result of multiplying two numbers of **a** and **b** bits needs at most **a + b** bits. Therefore, when analyzing a sequence of multiplications, one must also account for the growing length of intermediate operands.

Big-integer libraries may use fast multiplication algorithms such as Karatsuba or Fourier-transform-based methods when bit count is sufficiently large. Those algorithms improve the operation count compared to schoolbook multiplication, yet have constants and algorithm-switching thresholds; for small numbers, the simpler method is sometimes faster.

### 4.5. Division and modulo

Integer division produces a quotient and remainder. Long division in binary processes quotient positions, compares the dividend or intermediate remainder with the divisor, and performs subtraction and bit shifts.

For two numbers of length around **b** bits, basic long division has bound \(O(b^2)\). The specific cost depends on the division algorithm and representation; big-integer libraries may use faster methods.

Division is usually more expensive than addition and comparison. When an algorithm performs many divisions on large numbers, they should not be lumped into constant cost if the model under consideration is the bit model.

### 4.6. Bit shifts and bitwise operations

Shifting a **b**-bit integer left by **k** positions corresponds to multiplying by \(2^k\) in unsigned integer arithmetic, assuming no overflow limit. Shifting right corresponds to taking the integer floor when dividing by \(2^k\) for non-negative numbers.

If the result is stored as a new representation, shifting may have to copy or create additional bits, so cost depends on result length. In a model with slice or reference representations, some operations may be done in near-constant time, yet materializing the result still incurs storage cost. The implementation model must be stated before drawing conclusions.

## 5. Summary table of arithmetic costs

For two operands of at most **b** bits, common bounds for basic algorithms are:

| Operation | Basic time bound | Notes |
|---|---:|---|
| Comparison | \(O(b)\) | Can stop early upon encountering differing bits |
| Addition | \(O(b)\) | Propagates carry bit |
| Subtraction | \(O(b)\) | Propagates borrow bit |
| Schoolbook multiplication | \(O(b^2)\) | Faster multiplication algorithms exist |
| Long division | \(O(b^2)\) | Also depends on division algorithm |
| Bitwise AND, OR, XOR | \(O(b)\) | Processes bit positions |
| Copying a number | \(O(b)\) | If creating an independent copy |

The bounds above assume the input representation is already in place and measure the work of processing bits. When accounting for the entire program, one must also add the costs of reading, parsing, allocating, writing, and outputting results.

The table should not be read as a fixed rule for every library or every size. A library may switch to a different algorithm when operand length crosses a certain threshold. The model still needs to describe the algorithm actually assumed.

## 6. Memory in the bit model

If an integer needs **b** bits, just the data representing that number requires \(\Theta(b)\) bits of memory. An operation creating a new result may need additional memory for the result and intermediate variables.

For example:

- Adding two **b**-bit numbers has a result of length at most **b + 1** bits.
- Multiplying two **b**-bit numbers has a result of length at most **2b** bits.
- A list of **n** numbers, each at most **b** bits, needs \(O(nb)\) bits to store the values, excluding pointers, lengths, signs, and structural overhead.
- An **r × c** matrix containing numbers of at most **b** bits needs \(O(rcb)\) bits for numeric data.

When reporting space complexity, distinguish input storage from auxiliary space. If a multiplication algorithm creates a copy of each operand and a result, peak memory can be much larger than an in-place update algorithm. Intermediate result lengths must also be accounted for, especially in exponentiation or repeated products.

## 7. Example: Fibonacci and the cost of large additions

The Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1,\qquad F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Simple iterative algorithm (with **n** a non-negative integer):

~~~text
FIBONACCI(n):
    if n == 0:
        return 0
    a = 0
    b = 1
    for i = 2 to n:
        c = a + b
        a = b
        b = c
    return b
~~~

If using the unit-cost model and treating each addition as \(O(1)\), the algorithm performs \(O(n)\) additions. This conclusion counts arithmetic operations, yet does not account for the length of the numbers.

In the bit model, \(F_n\) has \(\Theta(n)\) bits. This can be seen from the growth rate of Fibonacci numbers: \(F_n\) is approximately \(\varphi^n/\sqrt5\), with \(\varphi=(1+\sqrt5)/2>1\); taking base-2 logarithms shows the bit count grows linearly with **n**.

At the step computing \(F_i\), the operands have length \(O(i)\) bits. Adding two such numbers takes \(O(i)\) bit operations. The total cost of the additions is:

\[
\sum_{i=2}^{n}O(i)=O(n^2).
\]

Therefore, the iterative Fibonacci algorithm uses \(O(n)\) arithmetic additions yet has \(O(n^2)\) bit cost under basic binary addition. Memory storing two consecutive numbers has length \(O(n)\) bits, so auxiliary space under the bit model is \(O(n)\).

This example shows that operation count alone is insufficient to describe cost when operand sizes grow during execution.

## 8. Example: exponentiation and result length

Consider the problem of computing \(x^e\) for a positive integer **x** and a non-negative integer exponent **e**.

Repeatedly multiplying **e** times requires **e** multiplications, yet the bit count of the result grows with **e**. When \(x\ge2\), the bit length of \(x^e\) is approximately:

\[
\ell(x^e)=\lfloor e\log_2 x\rfloor+1.
\]

Even with an algorithm using only \(O(\log e)\) multiplications such as fast exponentiation, the final multiplications can operate on numbers whose length is proportional to **e**. Thus, one cannot conclude bit time is \(O(\log e)\) solely from the multiplication count.

If **e** is given in binary and has **b** bits, its value can be close to \(2^b\). When \(x\ge2\), merely writing out the full result already requires \(\Theta(e)\) bits, which can be \(\Theta(2^b)\) bits in terms of the exponent's encoding length. No algorithm can output the entire result in time smaller than the output size.

A different problem is computing \(x^e \bmod m\), i.e., needing only the remainder modulo **m**. Then intermediate values can be kept below the size of **m**, instead of producing a gigantic exponentiated number. Modular exponentiation by repeated squaring requires only \(O(\log e)\) modular multiplications; if **m** has **b** bits and schoolbook multiplication is used, each modular multiplication has bit cost of order \(O(b^2)\), aside from division or remainder-reduction cost depending on the chosen algorithm. This is why modular exponentiation is usually tractable whereas directly outputting \(x^e\) is not.

## 9. Analyzing algorithms by bit size

When an algorithm processes variable-length integers, the following procedure can be used:

1. **Identify input encoding.** Are integers given in binary, decimal, or another base? How many numbers are there? What is each number's length?
2. **Set bit parameters.** Use **b**, **a**, **c**, or total length **B** to describe operand sizes.
3. **List arithmetic operations.** Count additions, multiplications, divisions, comparisons, and bitwise operations.
4. **Assign cost to each operation.** Use operand length at the exact time of execution; do not assume every operation processes the same number of bits.
5. **Sum costs across the whole algorithm.** If operand size grows gradually, sum across steps or loop iterations.
6. **Account for result size.** Check the bit count of outputs and intermediate values.
7. **Account for memory.** Sum the sizes of data, results, and auxiliary regions existing simultaneously.

### 9.1. Example: summing a sequence of large numbers

Suppose there are **n** non-negative integers, each at most **b** bits. We add them all into a sum variable.

At step **i**, the sum of **i** numbers may need more than **b** bits. Because each number is less than \(2^b\), the sum does not exceed \(i(2^b-1)\), so the maximum sum length is:

\[
b+\lceil\log_2 i\rceil
\]

bits, with a minor adjustment convention for the case when the sum is 0.

The **i**-th addition processes numbers of length at most \(O(b+\log i)\). The total cost of **n** additions is:

\[
O\left(\sum_{i=1}^{n}(b+\log i)\right)
=O(nb+n\log n).
\]

This bound shows that even when each input number has only **b** bits, the sum variable can still grow longer than **b** bits as the number of elements increases.

### 9.2. When bit counts are uneven

If the numbers have lengths \(b_1,\ldots,b_n\), the cost of summing the sequence needs to consider the length of the intermediate sum after each step. A simple bound can use the total input data length plus the growth cost of the sum; if all numbers have maximum length **b**, we return to the bound above.

One should not mechanically multiply the maximum length by the number of operations if operand sizes vary sharply. That approach sometimes still gives a valid upper bound, yet can be loose and obscure the algorithm's structure.

## 10. Arbitrary integers and machine words

In many languages, machine integer types have fixed width, such as 32 or 64 bits. When a value exceeds that type's range, the program may overflow, raise an error, or require a big-integer library.

Some libraries represent large integers using an array of digits or machine-word chunks. For example, a **b**-bit number is stored as approximately:

\[
\left\lceil\frac{b}{w}\right\rceil
\]

chunks, if each chunk has **w** bits.

In the word-RAM model, if **w** is a fixed machine word width, an operation on one chunk can be treated as constant. Yet a **b**-bit integer requires multiple chunks when \(b>w\); adding the whole number still requires processing roughly \(\lceil b/w\rceil\) chunks. Therefore, the word model and bit model can be related, but one must not confuse "one machine word" with "an arbitrarily large integer taking only one operation".

When using machine integer types, in addition to time one must check representation limits. A multiplication can overflow even if the mathematical algorithm has been proved correct. When using arbitrary-precision integers, overflow can be avoided by expanding memory, yet time and memory costs grow with number length.

## 11. Common pitfalls

- **Counting every arithmetic operation as one unit in all cases.** This ignores operand bit length.
- **Using numeric value as input size.** For binary-encoded integers, input size is the bit count, approximately the logarithm of the value.
- **Ignoring intermediate result length.** Multiplication and exponentiation can produce numbers much larger than the input.
- **Counting only the number of multiplications.** An algorithm with few multiplications can still take a lot of bit time if those multiplications process very long operands.
- **Ignoring output size.** If the result has millions of bits, just writing the result already takes time proportional to the bit count.
- **Not stating the assumed arithmetic algorithm.** The bound for schoolbook multiplication differs from bounds for fast multiplication algorithms.
- **Confusing arbitrary-precision integers with machine integers.** Fixed integer types have representation limits; arbitrary-precision integers require multiple machine words as length grows.
- **Not accounting for intermediate memory.** Operand copies, results, and temporary regions can increase peak memory significantly.

## 12. Self-check exercises

1. In what value range does a positive **b**-bit integer lie?
2. Why can a loop executing **N** times take exponential time in the bit length of **N**?
3. Under the basic binary algorithm, how many bit operations does adding two **b**-bit numbers require?
4. Why does schoolbook multiplication of two **b**-bit numbers have bound \(O(b^2)\)?
5. The iterative Fibonacci algorithm performs \(O(n)\) arithmetic additions. Why is its bit cost \(O(n^2)\) under basic addition?
6. Fast exponentiation uses only \(O(\log e)\) multiplications. Why does that not imply the result \(x^e\) can be produced in \(O(\log e)\) bit time?
7. If a **b**-bit integer is stored in **w**-bit chunks, approximately how many chunks are needed?

**Suggested answers**

1. \(2^{b-1}\le N<2^b\).
2. Because **N** can be close to \(2^b\), the iteration count can grow exponentially in **b**.
3. \(O(b)\), because at most **b** bit positions and the final carry bit must be processed.
4. There are roughly **b × b** bit pairs that must be multiplied and added into result positions.
5. At step **i**, Fibonacci numbers have \(O(i)\) bits; total cost is \(\sum_{i=1}^{n}O(i)=O(n^2)\).
6. Operands and results grow in length with the exponent; just the full result can require \(\Theta(e)\) bits when \(x\ge2\).
7. \(\lceil b/w\rceil\) chunks.

## 13. Key takeaways

The bit-cost model treats representation length as part of the problem size. Big-integer addition typically requires linear time in the bit count; schoolbook multiplication requires quadratic time in length when both operands have the same size. Successive operations can cause operands and results to grow longer, so cost must be evaluated at each step rather than merely counting operation calls.

When analyzing algorithms handling variable-length integers, state the input encoding clearly, use bit counts as parameters, choose a cost model for each operation, sum costs according to operand lengths, and account for output size as well as intermediate memory. Doing so allows more accurate assessment of how well the algorithm scales to large numbers.
