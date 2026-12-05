# Word-RAM model and machine word size limits

## Word-RAM model and machine word size limits

When analyzing algorithms, we need a model to determine which operations are counted as one unit of work, which operations take multiple steps, and to what extent data can be represented. The word-RAM model (Random Access Machine with machine words) is a common model for analyzing algorithms on modern computers. This model views memory as a collection of directly addressable cells, each holding a word of a fixed number of bits according to a parameter of the model.

The word-RAM model helps explain why many operations on machine integers, array accesses, and bit operations are treated as constant time. However, that assumption holds only when the data and operation results fit in one machine word, and the operation belongs to the primitive instruction set allowed by the model. When an integer is larger than one word, an address exceeds the representable range, or a calculation may overflow, we must account for extra cost or adjust the model.

This lesson belongs to the **Cost Models** chapter of module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. The word-RAM model is a foundation for understanding the cost of operations on numeric data and physical limits of representation.

After this lesson, learners can:

- Explain machine words and the word-RAM model.
- State the operations typically counted as one step in a specific word-RAM variant.
- Relate machine word length to input size and address space.
- Identify when an integer, index, or operation result no longer fits in a word.
- Distinguish word-operation cost from bit-level cost.
- Analyze examples of multi-word integers, arrays, bitsets, and calculations at risk of overflow.
- Choose appropriate model assumptions and state the limitations of complexity conclusions clearly.

## 1. What is a machine word?

Computers process data in bits. A **machine word** is a group of bits of length w that an architecture or abstract model treats as the basic unit of data for many processor operations.

If a word has w bits, it can represent \(2^w\) distinct bit patterns. For unsigned integers, the value range is typically:

\[
0 \le x \le 2^w-1
\]

For signed integers in two's complement representation, the value range is:

\[
-2^{w-1} \le x \le 2^{w-1}-1
\]

For example, if w = 8:

- Unsigned integers represent from 0 to 255.
- Two's complement signed integers represent from -128 to 127.

A machine word does not necessarily correspond to a single data type in every language. An architecture may have 64-bit integer registers, while an integer type in a language may have a different size depending on the platform. Pointers, memory addresses, and integers may also have different widths. Therefore, during analysis, it is necessary to specify whether one is using the abstract model's machine word or a specific data type of a real machine.

The machine word length w is measured in bits. As w increases, a word can hold larger numbers and encode more states. However, operations on a wider word may have different physical costs on different architectures. Word-RAM abstracts that cost via the model's unit convention.

## 2. The word-RAM model

Word-RAM is a random access machine model in which:

1. Memory consists of cells accessible by address.
2. Each cell holds a w-bit word.
3. The address of a cell can be represented in one word.
4. Primitive operations specified by the model on one or a few words have unit cost.
5. Accessing a memory cell by address is counted as a constant-cost operation.

A word-RAM variant typically treats the following operations as O(1), provided operands and results fit in the specified number of words:

- Reading or writing a memory word.
- Adding, subtracting, and comparing machine integers.
- Logical and bitwise operations such as AND, OR, XOR, NOT.
- Shifting bits left or right within valid bounds.
- Some variants also count multiplication, division, modulo, or other operations as O(1).

The set of primitive operations is not completely identical across all sources. Some models allow multiplication in constant time, while others restrict this operation or place other conditions on it. Thus, an analysis needs to state the assumed instruction set clearly.

### 2.1. What does random access mean?

In word-RAM, random access means the program can pick an address and read or write the corresponding cell in constant cost, without traversing cells located before that address.

For example, if A is an array of n words:

    x = A[i]

then fetching A[i] is treated as O(1), provided the address calculation is valid and reading one word belongs to the model.

This differs from finding the i-th element in a singly linked list. To reach the i-th node, the program typically must follow i links, so the cost is O(i) in that case. The same positional access request has different costs depending on the data structure and access model.

### 2.2. Conditional unit cost

Suppose adding two integers is treated as an O(1) operation. That means the two operands and the result are represented within the number of words allowed by the model. If each number has millions of bits, addition is no longer a single word addition.

Similarly, comparing two 64-bit keys can be a single machine operation. Comparing two integers thousands of bits long must examine multiple words or bits.

Therefore, the statement "addition is O(1)" always implicitly contains assumptions about operand size and the model's operation set.

## 3. Choosing word length based on input size

In asymptotic analysis, w is usually not treated as a constant independent of input size. A common assumption is:

\[
w = \Theta(\log n)
\]

where n is the input size under a specific convention, such as the number of elements or data cells needing to be addressed.

An important reason is that a word must have enough bits to represent the addresses of memory cells. To distinguish n addresses, at least:

\[
w \ge \lceil \log_2 n \rceil
\]

bits are required, ignoring minor differences regarding 0-based vs. 1-based indexing and addressing units. When n grows exponentially, the number of bits needed for an address grows only linearly in log n.

For example:

| Number of locations to address | Minimum bits to encode an address |
|---:|---:|
| 16 | 4 |
| 256 | 8 |
| 1.024 | 10 |
| 1.048.576 | 20 |
| About one billion | 30 |

This table illustrates the number of bits needed to encode a number of locations. Real systems may reserve certain address patterns for special purposes or restrict the usable address space.

### 3.1. Why is w = Theta(log n) commonly used?

If w is too small compared to log n, a word cannot hold addresses for the entire memory region of n cells. If w is much larger than log n, the model may still be valid, but a word can pack far more information than necessary to address the input.

The assumption w = Theta(log n) creates a balanced model commonly used in algorithm theory:

- A word is sufficient to hold the address of a location in an input of size polynomial in n.
- Numbers with values polynomial in n can fit in a word if their bit count is O(log n).
- Certain operations on a single word are counted as O(1).
- Data with more than O(log n) bits must be represented across multiple words or analyzed using a more detailed model.

Not every problem has w = Theta(log n). If the input contains very large numbers, the representation length of values can be an independent parameter. In that case, an additional parameter b should be used to denote the number of bits of an operand and express complexity in terms of n, b, or w depending on the problem.

### 3.2. What can a word hold?

With w = Theta(log n), a word can hold an integer of value polynomial in n. For instance, if n is the number of elements and each element has value not exceeding \(n^c\), where c is a constant, the number of bits needed to represent the value is:

\[
\lceil \log_2(n^c+1) \rceil = O(\log n)
\]

Therefore, that value can fit in one word when w is chosen large enough relative to constant c.

Conversely, a b-bit integer with b much larger than w cannot fit in a single word. Multiple words are needed to store that number and the cost of processing them must be accounted for.

## 4. Address space and memory access limits

A w-bit word has \(2^w\) bit patterns. If each pattern can serve as an address for a cell, the model can address at most \(2^w\) cells. This is the theoretical limit of the address space in the simple model.

If data consists of n elements and each element occupies c words, the total number of memory cells required is c n. To address this region, the word length must satisfy approximately:

\[
2^w \ge c n
\]

or:

\[
w \ge \lceil \log_2(cn) \rceil
\]

Since c is a constant, this condition remains of order \(\Theta(\log n)\).

One must distinguish **addressability** from **actual memory allocation capability**. Having a large theoretical address space does not mean a machine has enough physical RAM to allocate all those cells. Word-RAM usually does not directly model physical RAM capacity, the operating system, memory fragmentation, or process limits.

### 4.1. Array indices and addresses

For an array A of n elements, valid indices are typically:

\[
0,1,\ldots,n-1
\]

Index i needs enough bits to represent values in this range. If w is large enough, i can fit in one word.

The byte address of element A[i] can be computed in the form:

\[
address(A[i]) = base(A) + i \times size
\]

where size is the number of bytes of one element. In word-RAM, this address calculation is typically abstracted into a constant-cost operation, provided the address and intermediate operations fit within the model's range.

If i or the product i * size exceeds the representable range of the address type, the calculation can overflow and produce an invalid address. That is a correctness and memory-safety bug, not merely a minor difference in running time.

### 4.2. Address space bound is not a data bound

A word may be wide enough to represent addresses of n elements, yet not necessarily wide enough to represent the sum of all values in the array.

For example, an array has n elements, each an unsigned integer not exceeding U. The maximum sum is nU. To store this sum in an unsigned word, one needs:

\[
w \ge \lceil \log_2(nU+1) \rceil
\]

The addressing condition may only require w >= ceil(log2 n), while the condition to store the sum may need many more bits if U is large.

When analyzing an algorithm, examine separately the bits needed for addresses, indices, individual elements, counters, and intermediate results.

## 5. Representation limits and overflow

A word has finite length and therefore can represent only a finite range of values. When a calculation produces a result outside that range, the behavior depends on the numeric type and language.

For w-bit unsigned integers, addition in some models may be interpreted modulo \(2^w\):

\[
x+y \pmod {2^w}
\]

For example, with w = 8, adding 250 + 10 modulo 256 gives 4. This is unsigned wraparound in the corresponding model.

For signed integers, one should not assume every language handles overflow identically. Some languages define signed overflow behavior, while some may treat it as undefined behavior or raise an exception in certain modes. Analysis must follow the semantics of the language under consideration.

### 5.1. Overflow in loop counters

Consider:

    for (i = 0; i <= limit; i++) {
        process(i);
    }

If limit equals the maximum value of the signed integer type, incrementing i on the final iteration may cause overflow. Then the assumption that i will become a number greater than limit may not hold under machine semantics.

A safe design uses a sufficiently wide type, checks conditions before incrementing, or changes how bounds are represented to avoid out-of-range operations. The appropriate approach depends on the language and performance requirements.

### 5.2. Overflow in size multiplication

Consider allocating an array of n elements, each occupying size bytes:

    bytes = n * size
    allocate(bytes)

If the multiplication n * size overflows the integer type, the program may request allocating a region smaller than needed. Afterward, writing to the array risks out-of-bounds access.

To specify the allocation operation, one must require the product to lie within the representable range and within memory limits allowed by the system. If n and size are non-negative integers, the check condition can be written before multiplication as:

\[
n \le \left\lfloor \frac{MAX}{size} \right\rfloor
\]

with size > 0 and MAX being the maximum value of the type used to store the byte count.

This example shows that the word-RAM model assists operation analysis, yet real implementation also requires considering type bounds and allocation failures.

## 6. Data larger than one word

When a value has b bits and b > w, we can split it into multiple parts, each containing at most w bits. These parts are often called limbs or digits in base \(2^w\).

The number of words needed to store the value is:

\[
k = \left\lceil \frac{b}{w} \right\rceil
\]

For example, a 256-bit integer stored on a machine with 64-bit words requires:

\[
k = \left\lceil \frac{256}{64} \right\rceil = 4
\]

machine words.

### 6.1. Adding two multi-word numbers

Suppose two unsigned numbers have k words, stored from least significant to most significant. Addition starts from the lowest word, adds the two words at the same position and the carry bit from the previous step, then propagates the carry bit to the next word.

Pseudocode:

    carry = 0
    for j = 0 to k - 1:
        sum = a[j] + b[j] + carry
        result[j] = low_word(sum)
        carry = high_carry(sum)

Each iteration processes a fixed number of words and executes a constant number of operations in the model. There are k iterations, so multi-word addition has cost:

\[
T(k)=\Theta(k)
=\Theta\left(\left\lceil \frac{b}{w}\right\rceil\right)
\]

The result may need an extra word if there is a final carry bit. Therefore, memory to store the result is also proportional to the number of words.

### 6.2. Comparing two multi-word numbers

To compare two unsigned numbers of the same length, one can traverse from the most significant word down to the least significant. The first differing position determines which number is larger.

In the worst case, all words are equal or differ only at the last word examined, so the cost is:

\[
T(k)=O(k)
\]

If the two numbers differ at the highest word, the algorithm can stop early. However, worst-case analysis remains O(k).

### 6.3. Multiplying multi-word numbers

Schoolbook multiplication of two k-word numbers can multiply each pair of words and add the products into appropriate result positions. There are roughly k squared word pairs, so the schoolbook multiplication algorithm has cost:

\[
T(k)=O(k^2)
\]

Faster multiplication algorithms exist for very large numbers, but they require separate modeling and analysis. The core point is that multiplying two single-word numbers can be O(1) in word-RAM, whereas multiplying two multi-word numbers is not automatically O(1).

## 7. Word cost vs. bit cost

An algorithm can be analyzed by the number of word-RAM operations or by the number of bit operations. These two measures answer different questions.

- **Word cost:** counts operations on w-bit words according to the primitive instruction set of word-RAM.
- **Bit cost:** counts work at the bit level, often important when integer length is a significant part of the input.

If an algorithm processes n integers, each fitting in one word, scanning the array once takes O(n) word reads under word-RAM. If each number has b bits and the entire representation must be processed, the input size in bits is roughly nb bits. Bit cost must reflect the work on those bits.

There is no single conversion factor applicable to every algorithm. An AND between two words can process w bits simultaneously in one machine instruction; whereas adding two b-bit numbers may have to propagate a carry across many positions. Thus, one must look at the operation type and implementation to translate from word operations to bit operations.

### 7.1. When do the two models give the same order?

If w is a fixed constant in the deployment environment, a word operation processes at most a fixed number of bits. Then the number of word operations and the number of bit operations typically differ only by a constant factor for suitable operations.

In asymptotic word-RAM analysis, w often grows as log n. Then one word operation can process \(\Theta(\log n)\) bits. Word-level computation can exploit bit-level parallelism, so one cannot simply replace every word operation with exactly one bit operation.

If complexity analysis of large integers is needed, keep b or k as a parameter. For example, adding two b-bit numbers using a multi-word representation costs O(ceil(b/w)) word operations and O(b) bit work under ordinary sequential addition.

### 7.2. Input length must be measured properly

An integer with a very large value does not necessarily have a short input. If an integer is input in binary with b bits, just reading the representation already takes \(\Omega(b)\) bit operations in a bit-by-bit reading model.

If analysis only uses the element count n while ignoring the length b of each element, the conclusion may not reflect the true input size. For large numeric data, one should distinguish:

- n: number of elements.
- b: number of bits per value or maximum bit length.
- w: number of bits in a machine word.
- k = ceil(b/w): number of words needed for one value.

## 8. Examples of analysis under word-RAM

### 8.1. Scanning an array of machine integers

    sum = 0
    for i = 0 to n - 1:
        sum = sum + A[i]

Assume each element fits in one word, the sum also does not overflow, and reading, adding, and incrementing the index belong to word-RAM's constant-cost operations.

The loop runs n iterations. Each iteration has a constant number of operations, so:

\[
T(n)=\Theta(n)
\]

If auxiliary memory beyond the input array is needed, the variables sum and i each occupy a fixed number of words. Hence, auxiliary memory is O(1) words.

If the sum may require b bits greater than w, the accumulator must use multiple words. Then the addition cost per iteration can be O(ceil(b/w)) words when the sum has length b bits, and total cost must be recalculated based on the length of the intermediate sum.

### 8.2. Bitset representing n flags

Suppose we need to store n Boolean values. A simple approach using one word or one byte per flag will need O(n) storage units. If w flags are packed into one word, the number of words needed is:

\[
\left\lceil \frac{n}{w} \right\rceil
\]

One AND, OR, or XOR on a word can update up to w flags simultaneously in word-RAM. For example, to toggle a group of flags, we XOR the data word with a bitmask.

If all n flags must be traversed by handling each bit individually, the operation count may still be O(n). If the algorithm processes whole words using bitwise operations, the number of word operations can drop to O(ceil(n/w)) for a block-processing pass, depending on output requirements and available operations.

This is a form of bit-level parallelism: one word instruction acts on multiple independent bits. This benefit appears only when the encoding and operations allow block processing.

### 8.3. Checking whether a number fits in one word

An unsigned number x fits in w bits when:

\[
0 \le x < 2^w
\]

If x is stored across multiple words, checking whether it fits in one word can be done by testing whether all words higher than the lowest word are 0. With k words, the worst-case cost is O(k).

### 8.4. Summing large values

There are n non-negative integers, each at most U. The maximum sum is nU. If only one unsigned word is used, we must ensure:

\[
nU \le 2^w-1
\]

If this condition does not hold, overflow may occur. There are three ways to handle this:

1. Choose a numeric type or w large enough to hold the sum.
2. Use a multi-word representation for the accumulator variable.
3. If the problem only needs a result modulo M, specify the modulo M computation clearly and prove the algorithm meets that requirement.

Overflow should not be silently ignored because the post-overflow result can differ completely from the mathematical result.

## 9. Impact of word-RAM on complexity notation

When writing O(n), state clearly what n measures and what one computation step is. In word-RAM, O(n) usually means O(n) word operations, under the stated assumptions on w and the instruction set.

If an algorithm processes n elements, each occupying one word, an array scan is usually O(n) word operations. If each element is a b-bit integer and b is larger than w, a scan may still read O(n ceil(b/w)) words, not counting the cost of processing each number's content.

One can keep both n and w in the expression:

\[
T(n,w)
\]

or keep n and b:

\[
T(n,b,w)
\]

Only afterward substitute w = Theta(log n), if that assumption fits the problem. This avoids hiding costs that depend on word length.

### 9.1. Examples of the same operation under different models

| Task | Word-RAM, operand fits one word | Multi-word representation |
|---|---|---|
| Reading an integer | O(1) words | O(ceil(b/w)) words to read the entire number |
| Adding two numbers | O(1) words if result fits one word | O(ceil(b/w)) words with sequential addition |
| Comparing two numbers | O(1) words | O(ceil(b/w)) words in worst case |
| Reading A[i] | O(1) if address valid and fits word | May need multiple reads if element spans multiple words |
| ANDing two words | O(1) word operations | Must account for processing the entire word sequence |

This table assumes multi-word representation in w-bit chunks and standard sequential operations. Specialized algorithms or vector-capable hardware can alter the cost.

### 9.2. Stating the model explicitly in a solution

An analysis can state:

"We use word-RAM with w = Theta(log n)-bit words. Word reads/writes, addition, comparison, and bitwise operations on one word have O(1) cost. Each input element and all indices fit in one word."

From that statement, the reader understands why a loop scanning n elements costs O(n), and knows the conclusion does not directly apply to arbitrary-length integers.

If multiplication or division is used as an O(1) operation, clearly state that it belongs to the assumed instruction set. Otherwise, analyze according to the algorithm implementing that operation.

## 10. Word-RAM and real computers

Word-RAM is a theoretical model, not a complete replica of a specific processor. The model simplifies many factors to highlight algorithm structure.

Several factors are typically not modeled in detail:

- Multi-level caches and cache hit probability.
- RAM access latency, memory bandwidth, and locality.
- Paging systems, virtual memory, and page faults.
- Disk or network I/O costs.
- Throughput differences between addition, multiplication, and division in hardware.
- Parallel execution, pipelining, and branch prediction.

Thus, two algorithms with the same word-RAM complexity can have significantly different actual running times. For example, an algorithm accessing an array sequentially can utilize cache better than one jumping randomly across many locations, even if both perform the same number of accesses in the abstract model.

When the goal is to prove an order of growth, word-RAM is a useful tool. When the goal is to predict actual running time, memory models, empirical measurements, and hardware characteristics must be added.

### 10.1. From model to empirical measurement

To test an algorithm on a real machine, one can:

1. Identify the data types and word widths used.
2. Check representation limits of indices, counters, and intermediate results.
3. Increase input size across multiple levels.
4. Measure time with data representative of the valid input domain.
5. Monitor memory, cache misses, or I/O if those factors matter.
6. Compare empirical trends with model predictions.

If measurements differ from predictions, check which costs were omitted by the model, such as non-contiguous memory accesses, repeated allocations, or integers exceeding one word.

## 11. Choosing a model that fits the problem

No single cost model fits every algorithm. Model choice depends on data types, input size, and the question to be answered.

| Situation | Model or parameters to watch |
|---|---|
| Array of machine integers, indices fit in one word | Word-RAM |
| Integers of arbitrary bit length | Bit model or word count k |
| Bitstrings, masks, and block operations | Word-RAM with bitwise operations |
| Data larger than RAM, read in blocks | External I/O model |
| Cache-dependent memory accesses | Cache model or empirical measurement |
| Multiple processors working together | Parallel model with span/time and total work |

When choosing word-RAM, explicitly specify:

- Whether w is treated as a constant or a function of n.
- What kinds of data each word can store.
- The set of primitive operations counted as O(1).
- Whether calculations can overflow and what overflow semantics apply.
- Whether the input can contain numbers larger than one word.
- Whether memory is measured in words or bits.

These assumptions make complexity conclusions verifiable and reusable.

## 12. Common errors

1. **Assuming every integer fits in one word.** Arbitrary-length integers require multiple words, and operations can take multiple steps.
2. **Saying every arithmetic operation is O(1).** Only operations specified by the model with conforming operands are counted that way.
3. **Forgetting word length when n grows.** In word-RAM analysis, w is usually tied to log n to suffice for representing addresses.
4. **Confusing address space with actual RAM capacity.** Addresses may be representable without enough physical memory to allocate them.
5. **Ignoring overflow.** Addition or multiplication can yield wrong results or behavior differing from unbounded integer arithmetic.
6. **Counting memory by elements without considering words per element.** A b-bit element may require ceil(b/w) words.
7. **Equating word-RAM with actual running time.** Cache, I/O, paging, and hardware can strongly affect performance.
8. **Not stating the model explicitly.** An O(n) conclusion is hard to interpret without knowing whether n is element count or bit count, and what a step represents.

## 13. Self-check exercises

### Exercise 1: Computing words needed to store a number

A 192-bit integer is stored on a model with 64-bit words. How many words are needed?

**Answer:**

\[
k = \left\lceil \frac{192}{64} \right\rceil = 3
\]

3 words are needed.

### Exercise 2: Word length for addressing

A structure needs to address 1,024 memory cells. Ignoring reserved addresses, at least how many bits are needed to encode an address?

**Answer:**

\[
w \ge \lceil \log_2 1024 \rceil = 10
\]

At least 10 bits are needed.

### Exercise 3: Checking sum capacity

There are 100 unsigned integers, each not exceeding 1,000. How many unsigned bits are needed to hold the maximum sum?

**Answer:**

The maximum sum is:

\[
100 \times 1000 = 100.000
\]

Minimum number of bits:

\[
w = \lceil \log_2(100.000+1) \rceil = 17
\]

Since \(2^{16}=65.536\) is insufficient and \(2^{17}=131.072\) is large enough, 17 bits are needed.

### Exercise 4: Cost of multi-word addition

Two unsigned numbers both have b bits, represented using w-bit words. How many word operations does sequential addition require in the worst case?

**Answer:**

Each addition iteration processes a pair of words and a carry bit. There are:

\[
k = \lceil b/w \rceil
\]

words, so the cost is O(ceil(b/w)) word operations.

### Exercise 5: Distinguishing model assumptions

A solution states that the algorithm performs n multiplications and therefore runs in O(n). What condition needs to be clarified?

**Answer:**

It must be stated clearly that multiplication belongs to word-RAM's O(1) primitive operations and that both operands as well as the result fit in the allowed number of words. If operands are multi-word numbers, multiplication cost must be calculated according to representation length.

## 14. Procedure for analyzing an algorithm using word-RAM

When starting an analysis, proceed step by step:

1. Identify input size parameters: element count n, bit count b, or other value-domain parameters.
2. Choose word length w and explain the relationship between w and n or b.
3. Determine whether elements, indices, addresses, and intermediate results fit in one word.
4. List the set of operations counted as O(1) in the model.
5. Check for overflow possibility and address validity.
6. Count word operations, storage words, and the cost of multi-word values.
7. If needed, switch to bit analysis, I/O, cache, or empirical measurement.
8. Explicitly record limitations of the conclusion and architecture-dependent assumptions.

The word-RAM model provides a consistent way to analyze algorithms operating on data sized to fit machine words. The word-length limit reminds us that constant-time operations always have an applicability scope. When data exceeds that scope, cost must be measured by words or bits, while verifying the correctness of representation and intermediate results.
