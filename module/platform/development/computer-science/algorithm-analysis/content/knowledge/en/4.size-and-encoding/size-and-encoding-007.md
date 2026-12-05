# Binary encoding, unary encoding, and effects on polynomial classification

When analyzing an algorithm, we often say the running time is O(n), O(n log n), or O(2^n). These notations carry complete meaning only when we specify what n measures. For numeric data, there is a vast difference between the value of a number and the number of characters or bits used to represent that number. An integer N can be written using about log₂(N) bits in binary, yet requires N symbols in unary encoding. Therefore, an algorithm running linearly in the value N can be polynomial in unary encoding length, yet exponential in binary encoding length.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we evaluate algorithms by input scale using asymptotic notation, loop analysis, recurrence relations, probability, lower bounds, and experimental measurement. To classify time as polynomial accurately, we must first understand how the input is encoded and measure size by representation length. This lesson focuses on binary encoding, unary encoding, the bit-cost model, and pseudo-polynomial algorithms.

After this lesson, you can:

- Describe how to represent an integer using binary encoding and unary encoding.
- Compute or estimate the representation length of numeric data.
- Explain why polynomial time must be measured in terms of encoded input length.
- Distinguish polynomial algorithms from pseudo-polynomial algorithms.
- Analyze examples where the same algorithm receives different classifications under binary encoding and unary encoding.
- Recognize the impact of large number length on operation costs and output size.

## 1. Input size is representation length

In complexity analysis, the symbol n usually stands for input size. For an array, n may be the number of elements. For a graph, size can be described by vertex count V, edge count E, and label representation lengths. Yet for an integer N, we must distinguish:

- **Numeric value:** the mathematical magnitude of N.
- **Representation length:** the number of symbols needed to encode N under a specific convention.

These two quantities do not grow at the same rate. A number with a very large value can still be represented by a relatively short bit string.

### 1.1. Why distinguish the two quantities?

Consider N = 1,000,000,000. This value is one billion, yet its binary representation needs only about 30 bits. If an algorithm executes one iteration for each unit from 1 to N, it performs about one billion iterations, even though the input is only about 30 bits long when N is written in binary.

When studying computational complexity, we usually measure time in terms of the length of the input string. Let L be the representation length. An algorithm runs in polynomial time if there exist constants c, k such that running time does not exceed cL^k for sufficiently large L, under the computation model being considered.

If L is replaced with the numeric value N without stating an encoding convention, one can misclassify an algorithm. An O(N) algorithm is linear in the value N, yet may not be polynomial time in the bit count of N.

### 1.2. Length of a multi-component input

An input often is not just a single number. For example, a problem has n integers a₁, a₂, ..., aₙ. The input length must include:

- The number of elements.
- The representation length of each number.
- Delimiters or structures used to mark field boundaries.
- Auxiliary information such as element count, matrix dimensions, or vertex labels.

If the numbers are binary encoded, the general length has a form close to the sum of bit lengths of the numbers plus structure-description cost. One cannot simply take n as the size if each element can contain an integer with a very large number of bits.

For data with a fixed size per element, n is usually an appropriate proxy. For variable-length integers, the bit count of each value must be included.

## 2. Binary encoding

Binary encoding represents non-negative integers using the digits 0 and 1. Each position corresponds to a power of 2.

Example:

    13 = 1101₂
       = 1*2^3 + 1*2^2 + 0*2^1 + 1*2^0

The number 13 needs 4 bits. The number 8 needs 4 bits when written in canonical form as 1000₂.

For a positive integer N, the binary length without redundant leading zeros is:

    L₂(N) = floor(log₂ N) + 1

Therefore:

    2^(L-1) <= N < 2^L

where L is the number of bits of N.

This shows that an L-bit number can have a value nearly as large as 2^L. Numeric value grows exponentially in representation length.

### 2.1. Binary length examples

| Value N | Binary representation | Number of bits |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 13 | 1101 | 4 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |
| 1,000 | 1111101000 | 10 |

Each time the number of bits increases by 1, the representable value range nearly doubles. Therefore, bit count and numeric value cannot be treated as two equivalent ways of writing the same measure.

### 2.2. Zero and signed integers

Zero is usually represented by a single 0 bit. For negative integers, there are several conventions such as sign-magnitude, two's complement, or other signed encodings. Representation length then also includes sign information or a sign-determination convention.

In asymptotic analysis, small differences like adding a sign bit usually do not change the order of length. However, the exact convention must be known when computing representation bounds, overflow, or bit-level operation costs.

## 3. Unary encoding

*Unary encoding* represents a non-negative integer N using N identical symbols, usually N characters of 1. A terminating symbol can be added to separate boundaries between numbers.

Examples:

| Value N | Illustrative unary encoding | Data part length |
|---:|---|---:|
| 0 | empty string or dedicated symbol | 0 or 1 |
| 1 | 1 | 1 |
| 2 | 11 | 2 |
| 3 | 111 | 3 |
| 5 | 11111 | 5 |
| 8 | 11111111 | 8 |
| 13 | 1111111111111 | 13 |

For positive N, unary encoding length is:

    L₁(N) = N

If a terminating symbol is also used, the length is N + 1. Adding a constant term does not change the asymptotic order.

### 3.1. Direct comparison

For a positive integer N:

    L₂(N) = floor(log₂ N) + 1
    L₁(N) = N

For example, the number 1,000,000,000 needs about 30 bits in binary encoding yet needs one billion 1 symbols in unary encoding. Unary encoding is easy to describe and can be convenient in certain theoretical proofs, yet is very space-consuming for large numbers.

Unary encoding makes representation length directly proportional to numeric value. Binary encoding compresses the value logarithmically. This exact difference can change whether an algorithm is considered polynomial or exponential in input length.

## 4. Polynomial time is measured in encoding length

An algorithm is said to run in polynomial time if its running time is bounded by a polynomial in the length of the input string. If the input has L bits or symbols, we examine a bound of the form:

    T(L) = O(L^k)

where k is a constant independent of the input.

This measurement is foundational when defining complexity classes such as P and NP. An algorithm cannot be called polynomial simply because its running time is polynomial in the numeric value of a parameter, if that parameter can be exponentially large relative to representation length.

### 4.1. A loop running up to N

Consider the algorithm:

    i = 1
    while i <= N:
        do_constant_work()
        i = i + 1

The loop executes N iterations. Running time is O(N), assuming each iteration has constant cost under the model being considered.

**If N is unary encoded:** the input length L is approximately N. Time O(N) becomes O(L), which is polynomial in input length.

**If N is binary encoded:** the input length L is approximately log₂(N). We have N < 2^L, and N can be close to 2^L. Time O(N) can be O(2^L), which is exponential in input length.

Same loop, same value N, yet the encoding changes the input length and thus changes the time classification in terms of L.

### 4.2. Comparison table

| Property | Binary encoding | Unary encoding |
|---|---|---|
| Representation length of N | Θ(log N) | Θ(N) |
| Maximum value with L symbols | Order 2^L | Order L |
| Storing large numbers | Compact | Takes many symbols |
| Algorithm O(N) in value | Can be exponential in L | Polynomial in L |
| Converting to the other form | Binary to unary can take time in N | Unary to binary can be done in polynomial time in unary length |

Converting a number from unary to binary can count the symbols and write the binary result. The number of processing steps is proportional to the unary encoding length, plus the cost of manipulating the counter. Conversely, converting from binary to unary must output N symbols; if N has L bits then the output can be of length on the order of 2^L. Writing the output alone can take exponential time in L.

## 5. Why do pseudo-polynomial algorithms arise?

A *pseudo-polynomial* algorithm has running time polynomial in the numeric values of parameters and in the number of elements, yet not necessarily polynomial in the total bit length of the input.

Pseudo-polynomial algorithms frequently appear in combinatorial optimization problems with integer weights or capacities. They can be very useful when numeric values are small, yet do not guarantee polynomial time when values are binary encoded and can be very large.

### 5.1. Example: subset sum problem

Given n positive integers w₁, w₂, ..., wₙ and a target T. Does there exist a subset whose sum is exactly T?

A classic dynamic programming approach uses states based on reachable sums from 0 to T. A table can be built with n steps and T + 1 states per step, yielding O(nT) time and O(T) memory if space-optimized along one dimension.

This is polynomial time in n and the value T. But if T is binary encoded, the representation length of T is only about log₂(T). Therefore, O(nT) is not polynomial in the bit length of T in the general case.

If T is unary encoded, the representation length of T is Θ(T). Then O(nT) is polynomial in input size, assuming the encoding of weights and remaining parts is also fully accounted for.

Hence, O(nT) dynamic programming is called pseudo-polynomial for the binary-encoded version. It can still run well when T is moderate, yet provides no polynomial guarantee in bit count for all inputs.

### 5.2. Example: knapsack problem

In the 0/1 knapsack problem, each item has a weight and a value, and we select a subset of items such that total weight does not exceed capacity W while maximizing total value.

A common dynamic programming algorithm takes O(nW) time, where n is the number of items and W is the integer capacity. This is pseudo-polynomial time if W is binary encoded. W can be very large even though few bits are needed to represent it.

If W is small, dynamic programming by capacity can be an effective choice. If W is very large yet has few bits, other algorithms must be considered, such as dynamic programming by total value when suitable, approximation, parameterization, or search with pruning.

### 5.3. Polynomial in value does not mean polynomial in input

Suppose an algorithm has running time O(nW). To conclude it is polynomial in the input, we must compare W with the encoding length of W.

- If W is unary encoded, W is proportional to the number of symbols representing W.
- If W is binary encoded, the length is only proportional to log W.
- If W is not bounded by a polynomial in encoding length, the algorithm can take exponential time in bit count.

Thus, when seeing a bound like O(nT), O(nW), or O(nC), ask whether parameter T, W, or C is a numeric value or a representation length. This is a necessary step to distinguish polynomial time from pseudo-polynomial time.

## 6. Bit model and unit-cost model

Not only iteration counts depend on encoding. The cost of each individual operation can also change with the number of bits of the operands.

### 6.1. Unit-cost model

In the *unit-cost model*, basic operations such as addition, comparison, or multiplication are assumed to cost O(1), regardless of how large the operands are.

This model is convenient for analyzing algorithms on integers of fixed machine size or when focusing on control structure. However, if integers can have arbitrary bit counts, assuming every operation is O(1) can underestimate actual cost.

For instance, adding two integers with millions of bits does not take the same time as adding two 32-bit integers on a standard computer.

### 6.2. Bit-cost model

In the *bit-cost model*, we count cost according to the representation length of operands and results.

Some basic estimates for two numbers of at most L bits:

- Addition or subtraction via schoolbook algorithms requires O(L) bit operations.
- Comparison requires at most O(L) operations in cases where many bits must be inspected.
- Schoolbook multiplication requires O(L²) bit operations.
- Integer division can be performed by algorithms polynomial in L; faster algorithms can improve bounds, yet constant cost need not be assumed.

These bounds show that arithmetic operations can still be efficient in bit length, yet not all of them have constant cost.

### 6.3. Example of summing many large numbers

Suppose we need to add n integers, each having at most L bits. If using standard addition, each addition of two numbers costs O(L) or depends on result length. Adding n numbers sequentially gives a cost around O(nL) in a simple model, provided the result length does not exceed a significantly larger order.

If analyzed under the unit-cost model, we might simply count n - 1 additions and conclude O(n). The two results do not contradict each other; they use two different cost models. When inputs are arbitrary large integers, the bit model usually reflects representation and data-manipulation costs more clearly.

## 7. How can encoding change complexity classes?

Complexity classes are defined over input strings. For a decision problem, an algorithm must read an encoded string and answer Yes or No. Therefore, how mathematical objects are encoded is part of the definition of a computational problem.

### 7.1. Two versions of a problem

Two versions can be defined:

- **Binary version:** integers are written in standard binary encoding.
- **Unary version:** integers are written in unary encoding.

The two versions can describe the same mathematical question, yet have different input lengths. An algorithm running in polynomial time in unary length does not necessarily run in polynomial time in binary length.

For the same value N, binary encoding is much shorter than unary encoding. An algorithm performing N steps can be seen as linear in unary length yet exponential in binary length.

### 7.2. When does changing encoding not change classification?

Not every change of encoding changes complexity classes. If two encodings can be converted back and forth by algorithms running in polynomial time in input length, and the code length of each side is also bounded by a polynomial in the length of the other side, then they are considered polynomially equivalent for many classification purposes.

For instance, some simple graph encodings can differ in length yet convert back and forth in polynomial time in input size. In that case, choosing a reasonable representation does not change whether a problem has a polynomial-time algorithm.

Binary encoding and unary encoding of an integer do not have a two-way polynomial relationship for unbounded values:

- From unary to binary: length decreases sharply, and conversion can be done in polynomial time in unary encoding length.
- From binary to unary: output length can be on the order of value N, i.e., exponential in the number of input bits.

Because the second conversion direction can take exponential time, these two encodings are not polynomially equivalent in general.

### 7.3. Implications when talking about P and NP

P and NP are defined based on input length. When an integer can be represented using binary or unary encoding, the problem version being studied must be stated clearly.

A pseudo-polynomial algorithm does not automatically prove that a problem belongs to P in the binary version. Conversely, if a problem has a polynomial-time algorithm in binary encoding length, supplying that number in unary usually does not make it asymptotically harder: we can convert the unary input to binary in polynomial time in the unary length and then run the binary algorithm.

This distinction is often important when studying *weakly NP-hard* problems and pseudo-polynomial dynamic programming algorithms. One should not generalize that every NP-hard problem becomes easy under unary encoding; the effect depends on the specific structure of the problem and the encoded parameters.

## 8. Output size is also a limit

An algorithm cannot output a string longer than the number of operations it performs, if the computation model charges for writing each symbol. Therefore, output length is a natural lower bound on running time.

Consider the problem: receive an integer N in binary and print N symbols of 1 in unary encoding.

The input has L bits, with N possibly close to 2^L. The output has N symbols. Writing N symbols alone already requires Ω(N) time, which can be exponential in L.

This is not due to a poorly optimized algorithm. Any algorithm that must produce the full required output needs at least time proportional to the output length. If an algorithm running fast in the number of input bits is desired, the specification can ask to return a compressed form or another short representation instead of a giant unary string.

When analyzing a problem, check all three quantities:

- Input length.
- Computational cost to produce the result.
- Output length that must be written.

The output can be the reason a requirement cannot be satisfied in polynomial time in input length, even when the core computation is very simple.

## 9. Synthesis examples

### 9.1. Comparing N against a fixed threshold

The problem receives N and asks whether N is greater than 1000. Even if N is very large, one only needs to read and compare bits according to representation length. The algorithm runs in polynomial time in bit count. Whether N is binary or unary encoded creates no essential difficulty.

### 9.2. Printing all numbers from 1 to N

The algorithm has N iterations. With unary encoding, L = Θ(N), so O(N) time is linear in L. With binary encoding, L = Θ(log N), so time can be O(2^L). If each number is printed in binary, total output length must also be counted; yet outputting N items still causes output to grow very rapidly.

### 9.3. Summing from 1 to N

The iterative approach:

    total = 0
    for i = 1 to N:
        total = total + i

performs N iterations. If N is binary encoded, the number of iterations is exponential in the bit count of N.

We can use the formula:

    total = N * (N + 1) / 2

The formula requires only a few large-number arithmetic operations, yet cost must be evaluated in terms of bit lengths of operands and results. With big-integer multiplication, one cannot assume the whole calculation is O(1). Even so, standard arithmetic operations can be performed in polynomial time in bit count, so using the formula can be vastly more efficient than an N-iteration loop.

This example shows that changing algorithms can change complexity in representation length, not merely change constant factors.

### 9.4. Dynamic programming by target sum

For the subset sum problem, O(nT) dynamic programming can be suitable when T is small. If T is represented by a short binary string yet has a very large value, a table with T + 1 states may be infeasible. This is a classic example of a pseudo-polynomial algorithm.

## 10. Procedure for analyzing a problem with integers

When encountering an algorithm using integer parameters N, W, T, or C, follow these steps:

1. **Identify the encoding.** Is the number represented in binary, unary, decimal, or another format?
2. **Compute the representation length.** Let L be the number of bits or symbols needed; write the relationship between L and the numeric value.
3. **Determine the complete size variable.** If the input has multiple numbers, calculate total length of the numbers and structure-description cost.
4. **Re-read the time bound.** Does the bound depend on element count, numeric value, or bit count?
5. **Substitute values with functions of code length.** For example, if N has L bits then N can reach order 2^L.
6. **Classify.** If the bound is polynomial in L, the algorithm is polynomial in the chosen model. If the bound is polynomial in value yet can be exponential in L, the algorithm may be pseudo-polynomial.
7. **Account for arithmetic cost.** For large integers, estimate costs of addition, multiplication, division, and comparison by bit count.
8. **Check the output.** If results can be long in terms of numeric value, include the lower bound from writing output.

This procedure helps avoid drawing conclusions based on O notation without defining variable n. It also helps explain why a dynamic programming algorithm can be effective on practical data with small values yet is not polynomial time in general binary encoding size.

## 11. Self-check exercises

### Exercise 1: Computing encoding length

The positive integer N = 255 is represented in standard binary encoding and unary encoding. Compute the number of symbols in each representation.

**Reference answer:** 255 = 11111111₂, needing 8 bits. Unary encoding needs 255 symbols of 1. The two lengths differ by an order of magnitude: 8 versus 255.

### Exercise 2: Classifying a loop

An algorithm receives N in binary and executes N loop iterations, each having constant cost. Does the algorithm run in polynomial time in input length?

**Reference answer:** There is no such guarantee. If L is the bit count of N then N can be close to 2^L. Time O(N) can be exponential in L. If N is unary encoded then time O(N) is linear in encoding length.

### Exercise 3: Identifying a pseudo-polynomial algorithm

A dynamic programming algorithm runs in O(nT) time, where n is the number of elements and T is a binary-encoded target sum. Why does this bound not yet prove the algorithm runs in polynomial time in the input?

**Reference answer:** The binary length of T is only Θ(log T). The value T can grow exponentially in the number of bits, so O(nT) can be exponential in encoding length. This is a pseudo-polynomial bound.

### Exercise 4: Cost models

An algorithm adds n integers, each having at most L bits. Why does the conclusion of O(n) additions not fully describe time in the bit model?

**Reference answer:** O(n) only counts the number of additions. Each addition of L-bit integers incurs a cost depending on L, typically O(L) with standard addition. Thus total bit cost can be at the O(nL) level, depending on intermediate result lengths.

### Exercise 5: Output length

A program receives N in binary and must print N characters. If N has L bits, why can we not always print the result in polynomial time in L?

**Reference answer:** N can be close to 2^L, and the output contains N characters. Writing all characters alone requires Ω(N) operations, which can be exponential in L.

## 12. Key takeaways

Time complexity is classified by input representation length. For an integer N, binary encoding needs Θ(log N) bits, while unary encoding needs Θ(N) symbols. Therefore, an algorithm polynomial in numeric value is not necessarily polynomial in binary encoding length.

When encountering bounds such as O(nT), O(nW), or O(nN), determine whether those parameters are element counts, numeric values, or code lengths. If time is polynomial in value yet not polynomial in bit count, it may be a pseudo-polynomial algorithm. Finally, for large integers, calculate operation costs in bits and include output length; these two factors can substantially change the evaluation of an algorithm's efficiency.
