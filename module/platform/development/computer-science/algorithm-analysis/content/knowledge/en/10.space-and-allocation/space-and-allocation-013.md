# Element representation cost when value sizes are not fixed

In many basic problems, we assume each element occupies one fixed-size machine word. Under that assumption, an array of \(n\) elements typically requires \(O(n)\) memory and operations on one element can be treated as \(O(1)\). This assumption is useful, but it does not hold for every type of data. An integer can grow to millions of bits; a string can range from a few bytes to many megabytes; a record can contain lists or variable-length text fields.

When an element's representation size is not fixed, space and time must be analyzed in terms of **actual representation length**. Counting only the number of elements \(n\) can hide most of the cost. Two arrays both having one thousand elements—one holding 32-bit integers and the other holding variable-length strings—can have vastly different memory requirements and processing costs.

This lesson belongs to the **Space and Allocation** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement. In this lesson, we focus on determining the representation size of a single element, summing the sizes of multiple elements, and analyzing operation costs on variable-length data.

## Learning objectives

After this lesson, you will be able to:

- Distinguish the fixed-size machine-word model from the bit-level analysis model.
- Estimate the representation length of large integers and strings.
- Compute the memory of collections of non-uniformly sized elements.
- Analyze the costs of comparing, adding, multiplying, hashing, and copying variable-length elements.
- Choose appropriate size variables: element count, bit count, byte count, or total data length.
- Recognize when an algorithm polynomial in numeric value becomes pseudo-polynomial in input length.
- Clearly report assumptions about encoding, representation, and measurement units.

## 1. Why can each element not always be treated as a fixed unit?

Suppose an algorithm receives a list \(A\) of \(n\) elements. If each element has a fixed size of \(w\) bytes, the raw data portion requires:

\[
S(A)=wn=\Theta(n)
\]

However, if the \(i\)-th element has representation length \(b_i\) bits, the total data size is:

\[
B(A)=\sum_{i=1}^{n}b_i
\]

The minimum number of bytes to store these bits is approximately:

\[
\left\lceil\frac{\sum_{i=1}^{n}b_i}{8}\right\rceil
\]

excluding metadata, pointers, memory alignment, and allocator spare capacity.

If each element's length differs, total memory cannot be inferred from \(n\) alone. One of the following quantities is also needed:

- \(b_i\): representation length of the \(i\)-th element.
- \(b_{\max}=\max_i b_i\): maximum length of a single element.
- \(B=\sum_i b_i\): total representation length across all elements.

From these we obtain the bounds:

\[
B\leq n b_{\max}
\]

If every element has length at most \(L\), data memory is \(O(nL)\). If the total length \(B\) is known, writing \(O(B)\) more directly describes the amount of data that must be stored.

## 2. Two computational models: word-level and bit-level

### RAM model with fixed machine words

In the simple RAM model, we assume a machine word can hold an integer within a bounded range and basic operations on machine words have constant cost. With a \(w\)-bit machine word:

- An integer within one word's representable range can be stored in \(O(1)\) words.
- Accessing a word or adding two word-sized integers is usually treated as \(O(1)\).
- An array of \(n\) machine-word integers requires \(O(n)\) words.

This model fits when data is genuinely bounded by fixed numeric types, such as 32-bit or 64-bit integers, and the algorithm does not need to process values exceeding that range.

### Bit-level model

When integers can be arbitrarily long, a single value may require multiple machine words. In that case, we analyze in terms of the number of bits in the representation.

For a positive integer \(x\), the number of bits in its unsigned binary representation is:

\[
b(x)=\lfloor\log_2 x\rfloor+1
\]

For signed integers, the sign and encoding convention may add a small number of bits or metadata; in terms of growth order, the length remains:

\[
b(x)=\Theta(1+\log_2(|x|+1))
\]

Zero also needs at least one unit of representation, so the expression includes an added constant to avoid a length of 0.

A \(b\)-bit integer requires \(O(b)\) bits of storage, equivalent to \(O(b/w)\) machine words if each word has \(w\) bits. Adding two \(b\)-bit integers is no longer a constant-time operation in the bit model; the basic addition algorithm takes \(O(b)\) bit operations.

### Choosing the right model

| Data type and assumption | Typically suitable model |
| --- | --- |
| Integers always fit within 32-bit or 64-bit types | Word-level RAM |
| Arbitrary-precision integers that can grow in length | Bit-level analysis |
| Variable-length strings | Byte count or character/code point count, stating units clearly |
| Large files and block-based processing | I/O model and byte/block count |
| Records consisting of multiple variable-length fields | Total representation length of the fields |

No single model fits every problem. What matters is stating the model clearly before drawing conclusions about time or memory.

## 3. Representing large integers

### Representation length grows logarithmically with value

A positive integer \(x\) has \(b\) bits when:

\[
2^{b-1}\leq x<2^b
\]

Hence, the bit count grows logarithmically with the numeric value. For example, increasing a value from \(x\) to about \(2x\) typically adds only about one bit to the representation length, whereas increasing the bit count from \(b\) to \(2b\) enables representing exponentially larger values.

This creates two distinct size variables:

- \(x\): the numeric value being represented.
- \(b=\Theta(\log x)\): the representation length of the value.

Do not substitute \(x\) and \(b\) for each other during analysis.

### Example: storing numbers with the same bit count

Suppose there are \(n\) integers, each having at most \(b\) bits. The numeric data portion requires:

\[
S(n,b)=O(nb)\text{ bits}
\]

If using \(w\)-bit machine words, the corresponding bound is:

\[
O\left(n\left\lceil\frac bw\right\rceil\right)
\text{ machine words}
\]

If each number's length varies, letting \(b_i\) be the bit count of the \(i\)-th number, the total data portion is \(O(\sum_i b_i)\) bits.

### Arithmetic operations

For two integers of at most \(b\) bits:

- Comparison may need to inspect up to \(O(b)\) bits in the worst case.
- Addition and subtraction via the basic algorithm require \(O(b)\) bit operations.
- Grade-school multiplication requires \(O(b^2)\) bit operations; fast multiplication algorithms can improve this bound.
- Large-integer division also has a cost depending on operand lengths and the division algorithm used.

These bounds describe bit-operation counts in their corresponding models. Big-integer libraries may use different algorithms depending on operand size.

## 4. Strings and text encoding

A string does not necessarily have the same byte count as the number of characters a user sees. Before analyzing, define the length unit.

Common quantities include:

- Byte count: amount of encoded and stored data.
- Code unit count: basic unit of an encoding such as UTF-16.
- Code point count: number of Unicode code points.
- Grapheme cluster count: number of user-perceived character units.

These quantities are not always equal.

### UTF-8 and byte length

In UTF-8, one code point is encoded using one to four bytes. Thus, a string of \(L\) code points can have a byte count \(B_s\) different from \(L\), with:

\[
L\leq B_s\leq4L
\]

for valid UTF-8 encoded Unicode text, if \(L\) counts code points. Some visible characters can be formed from multiple combining code points, so the grapheme cluster count can differ as well.

If an algorithm scans byte by byte, time is usually described in terms of \(B_s\). If an algorithm processes code point by code point, it must decode the string and typically has cost linear in byte count or code point count depending on implementation. If operating on grapheme clusters, segmentation may require handling additional Unicode rules.

### String copying

Copying a string of length \(B_s\) bytes usually takes \(O(B_s)\) time and \(O(B_s)\) new memory if an independent copy is created. Passing a reference to a string may take only \(O(1)\) parameter memory, but does not reduce the memory already occupied by the original string.

For example, if a loop copies each string in a list:

~~~text
for s in strings:
    copy = clone(s)
    consume(copy)
~~~

where the byte length of the \(i\)-th string is \(B_i\), the total bytes copied is:

\[
\Theta\left(\sum_{i=1}^{n}B_i\right)
\]

If each copy is freed before the next iteration, peak temporary memory can be \(O(\max_i B_i)\). If all copies are retained, memory can be \(O(\sum_i B_i)\).

## 5. Total size of a variable-length collection

Let \(b_i\) be the representation length of the \(i\)-th element. When storing \(n\) elements, the total data portion is:

\[
B=\sum_{i=1}^{n}b_i
\]

If each element also needs fixed metadata of \(h\) bytes and \(B\) is measured in bits, total memory in bytes is close to:

\[
S=h n+\Theta(B/8)
\]

In asymptotic analysis, \(O(n)\) metadata may be smaller than total data when \(B\) is large, but should not be ignored when elements are very short.

### Example: list of usernames

Suppose a system stores \(n\) usernames. The byte length of the \(i\)-th name is \(L_i\). String data memory is:

\[
S_{\mathrm{strings}}=\Theta\left(\sum_{i=1}^{n}L_i\right)
\]

If each string is stored as a separate object, there are also metadata and pointers for each string, typically adding \(O(n)\) overhead. If a contiguous byte region with an offset table is used, metadata can also be organized as \(O(n)\).

If each name is known to have at most \(L_{\max}\) bytes, we have the upper bound:

\[
S=O(nL_{\max}+n)
\]

If the actual total length \(B=\sum_iL_i\) is known, writing \(O(B+n)\) reflects the data more tightly.

### Example: matrix of large integers

A matrix has \(r\) rows and \(c\) columns, where the element at cell \((i,j)\) has \(b_{ij}\) bits. Total data is:

\[
B=\sum_{i=1}^{r}\sum_{j=1}^{c}b_{ij}
\]

If every element has at most \(b\) bits, data memory is \(O(rcb)\) bits. If each element fits in a fixed numeric type, \(b\) is bounded by a constant and we can simplify to \(O(rc)\) machine words.

## 6. Operation costs on variable-length elements

When an operation reads or processes an entire element, its cost typically depends on the element's representation length.

### Comparison

Comparing two large integers can check their lengths first, then compare bits from the most significant position. In the worst case, two numbers have the same length and many identical leading bits, requiring inspection of up to \(O(b)\) bits.

Lexicographical comparison of two strings usually stops at the first differing position. If the common prefix has length \(p\) bytes or comparison units, the cost can be \(O(p+1)\); worst case is \(O(\min(B_1,B_2))\), or inspecting the entire shorter string if one string is a prefix of the other.

Therefore, a comparison is not necessarily \(O(1)\) when keys have unbounded length.

### Hashing

Computing the hash of a string or large integer usually requires reading its representation. Without a cached hash, hash computation time is typically \(O(B_s)\) for a \(B_s\)-byte string or \(O(b)\) for a \(b\)-bit integer.

A hash table may have \(O(1)\) expected bucket accesses, but total query cost for variable-length keys must also include hashing time and key comparison time. For a key of length \(L\), a query typically has a cost component at least proportional to the amount of key data that must be read, unless precomputed and cached hashes or metadata are used.

### Copying and conversion

If an operation creates an independent copy of an element, time and memory costs are usually proportional to representation length. Converting from string to number, decoding text, or normalizing Unicode also requires reading the input data and has cost proportional to length.

### Large-integer addition and multiplication

For two operands of at most \(b\) bits:

- Bitwise addition/subtraction takes \(O(b)\) time.
- Grade-school multiplication takes \(O(b^2)\) time.
- Fast multiplication algorithms reduce operation counts for large \(b\), though cost still depends on \(b\).

One should not take the constant-time arithmetic model of word-level RAM and apply it directly to arbitrary-length integers.

## 7. Loops over variable-length data

Consider a list of \(n\) strings. The following loop inspects every byte:

~~~text
for s in strings:
    for each byte in s:
        inspect(byte)
~~~

Let \(B_i\) be the byte count of the \(i\)-th string. Total operations equal:

\[
T=\Theta\left(\sum_{i=1}^{n}B_i\right)
\]

Setting \(B=\sum_i B_i\) as the total bytes of all strings, we get \(T=\Theta(B)\). If only \(n\) is used to describe the input, the conclusion omits information about data length.

### Additional fixed cost per element

If each string also requires a constant initialization or check operation, the total has the form:

\[
T(n)=\Theta\left(n+\sum_{i=1}^{n}B_i\right)
=\Theta(n+B)
\]

The \(n\) component matters when many elements are empty or very short. For instance, one million empty strings still incur the cost of iterating over one million elements and their metadata, even though total content bytes equal 0.

### Maximum length bound

If each element has length at most \(L_{\max}\), we have:

\[
B=\sum_{i=1}^{n}B_i\leq nL_{\max}
\]

Hence, time to process the entire dataset has the bound \(O(nL_{\max})\). If \(L_{\max}\) is a fixed constant of the application, the expression simplifies to \(O(n)\). If \(L_{\max}\) grows with the input, this parameter must not be dropped.

## 8. Sorting keys of varying lengths

A comparison-based sorting algorithm performs \(O(n\log n)\) comparisons in appropriate cases. If each key has variable length, each comparison may not be constant-time.

Let \(L_{\max}\) be the maximum length of a key in the chosen unit. A coarse bound for comparison sorting is:

\[
O(n\log n\cdot L_{\max})
\]

because each comparison may have to read up to \(L_{\max}\) units. This bound can be loose: many key pairs differ early, or prefixes are reused in specialized data structures.

If the total length of all keys is \(B\), some string-sorting algorithms can exploit common prefixes to achieve bounds in terms of total characters or bytes processed, though results depend on the algorithm and assumptions about alphabet, access patterns, and data.

The key points are:

- \(O(n\log n)\) may count only the number of comparisons.
- Actual time also depends on the amount of data read during comparisons.
- Memory can depend on both key count and total key length, as well as buffers or copies created.

## 9. Records with multiple variable-length fields

A record may contain integers, strings, sublists, and optional fields. Let the representation size of the \(i\)-th record be:

\[
R_i=h_i+\sum_{j=1}^{k_i}b_{ij}
\]

where \(h_i\) is fixed metadata or header, and \(b_{ij}\) is the representation length of the \(j\)-th field.

With \(n\) records, total data has the form:

\[
B_R=\sum_{i=1}^{n}R_i
\]

If an algorithm iterates and reads every field exactly once, time is typically at least proportional to the total amount of data that must be read:

\[
T=\Omega(B_R)
\]

and can be \(\Theta(n+B_R)\) if each record also requires a fixed dispatch cost. If the algorithm only reads selected fields, sum the lengths of the fields actually accessed rather than the entire record.

### Example: order processing

An order has an order ID, customer info, an item list, and free-text notes. The order ID has fixed length, while notes and item counts vary. If we count only the number of orders \(n\), we miss data volume growing with item counts and note lengths.

The input can be described using parameters:

- \(n\): number of orders.
- \(m\): total number of line items across all orders.
- \(B_{\mathrm{note}}\): total bytes of the notes.

If the algorithm inspects each line item and scans all notes, time can take the form \(O(n+m+B_{\mathrm{note}})\), depending on per-field processing costs. This is a more useful model than an expression in \(n\) alone.

## 10. Value magnitude and pseudo-polynomial complexity

An algorithm can be polynomial in numeric value \(W\), yet not polynomial in the representation length of \(W\). This phenomenon frequently appears in dynamic programming algorithms that use a numeric value as an array index.

### Example: dynamic programming by total weight

Suppose there are \(n\) items, each with positive integer weight \(w_i\), and a knapsack of capacity \(W\). One dynamic programming approach uses a table of size \(O(nW)\) and time \(O(nW)\).

If the input encodes \(W\) in binary, its representation length is only:

\[
b=\Theta(\log W)
\]

Therefore, \(O(nW)\) is polynomial in the value \(W\), but can grow exponentially in the bit count \(b\), because \(W\) can be approximately \(2^b\).

An algorithm whose time is polynomial in numeric value but not polynomial in encoding length is usually called **pseudo-polynomial**.

### Why does this distinction matter?

If capacity \(W=10^6\), an \(O(nW)\) table may already be large. Yet if \(W\) is represented in a couple dozen bits, input size in bits remains small. An \(O(nW)\) algorithm is not automatically a polynomial-time algorithm in input size under the standard complexity definition.

When evaluating numeric algorithms:

1. Determine whether the variable is a numeric value or a bit count.
2. Determine whether the input is binary-encoded, unary-encoded, or in another form.
3. Write complexity in terms of both value and representation length when needed.
4. Do not call an algorithm polynomial in input size if you have only proven it polynomial in numeric value.

## 11. Encoding and practical storage overhead

The bit or byte length of content is not all the memory a program uses. Language representation and the allocator can add management overhead.

### Objects and pointers

A string or large integer stored as a separate object may require:

- A header describing object type, length, or state.
- A pointer or reference from its containing structure.
- A data region holding the bytes or integer limbs.
- Padding for alignment according to processor requirements.
- Allocator metadata.

If each element has fixed overhead \(h\) bytes and content length \(B_i\), total memory of \(n\) objects is roughly:

\[
S=\Theta\left(nh+\sum_{i=1}^{n}B_i\right)
\]

When elements are very short, the \(nh\) term can account for a significant share. When content is very long, total data bytes may dominate.

### Spare capacity

A buffer may have capacity larger than length. If a string has 80 bytes of content while its allocated buffer is 128 bytes, memory allocated for content is 128 bytes plus metadata, even though logical length is only 80 bytes.

With structures that grow capacity by a constant factor, capacity usually does not exceed a constant multiple of length once data is present. Thus, asymptotic order remains linear in content bytes, though memory utilization ratios can differ noticeably.

### Compression and sparse representation

If data has repetitive structure, compressed encoding can reduce stored bytes. However:

- Compressed size depends on content, not only element count.
- Compression and decompression consume time.
- Random or incompressible data may not shrink in size.
- Structures storing only non-zero values can save memory for sparse matrices, but require storing indices and metadata.

During analysis, use the size of the representation that the algorithm actually receives or produces.

## 12. I/O cost by total data size

With variable-length data, record count is insufficient to predict I/O volume. A file of \(n\) short lines can be much smaller than a file of \(n\) lines containing long text.

Let \(B\) be the total bytes to read. If the device or I/O model transfers one block of \(M\) bytes at a time, the number of sequential block transfers is of order:

\[
\Theta\left(\left\lceil\frac{B}{M}\right\rceil\right)
\]

If the algorithm reads record by record and each record has variable size \(R_i\), total bytes equal:

\[
B=\sum_{i=1}^{n}R_i
\]

In practice, the number of system calls may differ from physical block transfers due to buffering, caching, and read-ahead. When analyzing I/O, clarify whether counting bytes, block transfers, or system calls.

### Reading everything versus streaming

**Reading all data into memory:**

~~~text
data = read_entire_file()
for record in parse(data):
    process(record)
~~~

If the file has \(B\) bytes, memory for the read content is \(O(B)\), and additional memory may be needed for parsed objects.

**Processing block by block or record by record:**

~~~text
while record = read_next_record():
    process(record)
~~~

If each record is processed and freed and only one buffer of size \(M\) is kept, temporary memory can be \(O(M+R_{\max})\), where \(R_{\max}\) is the largest record currently being processed. If an individual record can be huge, the buffer or parser still needs to handle that case.

Streaming reduces the need to hold the entire dataset, but does not eliminate the cost of reading and processing all \(B\) bytes.

## 13. Measuring memory and time for variable-length data

Benchmarks on data with varying element lengths must report more quantities than element count.

Record:

- Element count \(n\).
- Total bytes or bits \(B\).
- Average length and maximum length.
- Length distribution, such as percentiles p50, p95, and p99.
- Encoding format and in-memory representation.
- Whether parse, decode, copy, or serialize costs are included.
- Peak memory, total allocated bytes, and wall-clock time.

Two datasets with the same \(n\) but different \(B\) can yield very different times and memory. Reporting only \(n\) prevents readers from reproducing or explaining the results.

### Designing measurements

1. Generate data across multiple total sizes \(B\), not just multiple element counts \(n\).
2. Include short elements, long elements, and skewed distributions.
3. Keep the same logical content when comparing encodings or data structures.
4. Measure parse/decode, core processing, and serialization separately to pinpoint cost sources.
5. Measure peak memory to capture moments when copies or buffers coexist.
6. Repeat measurements and report how results are aggregated.
7. Record library versions, runtime, and numeric/string types used.

Empirical results complement theoretical analysis. If time is proportional to total bytes \(B\) over the tested data range, that is evidence consistent with linear processing in the amount of data read; it does not prove a bound for all inputs.

## 14. Process for analyzing variable-sized elements

When encountering a structure containing elements without fixed size:

1. Identify the data type and actual encoding.
2. Choose the length unit: bits, bytes, code units, code points, or field count.
3. Let \(b_i\) or \(B_i\) denote the length of the \(i\)-th element.
4. Compute total length \(B=\sum_i b_i\) and maximum length if needed.
5. Add metadata, pointers, and spare capacity according to the storage model.
6. Determine whether operations read the whole element or only access part of it.
7. Compute costs of comparison, hashing, copying, conversion, and arithmetic in terms of representation length.
8. For loops, sum costs per element rather than counting only \(n\).
9. For integers, distinguish numeric value from bit count; check for possible pseudo-polynomial algorithms.
10. State clearly the word model, bit model, or I/O model.
11. If evaluating an implementation, benchmark on data with representative length distributions and report both \(n\) and \(B\).

## 15. Common mistakes

- **Counting only elements:** ignoring that one element can occupy a few bytes or millions of bits.
- **Equating numeric value with representation length:** a value \(x\) has binary length \(\Theta(\log x)\), not \(\Theta(x)\).
- **Using the RAM model for arbitrary integers:** addition, comparison, and multiplication of large integers have costs depending on bit count.
- **Equating character count with byte count:** Unicode encodings can use multiple bytes per code point.
- **Counting only content while forgetting overhead:** objects, pointers, padding, and capacity also use memory.
- **Assuming a hash table always looks up in \(O(1)\) real time:** hashing and comparing long keys have costs proportional to key length.
- **Using only average length:** a few very long elements can dominate peak memory or tail latency.
- **Omitting total data size:** two datasets with the same \(n\) can differ greatly in total bytes \(B\).
- **Confusing polynomial in value with polynomial in input length:** pseudo-polynomial algorithms can grow exponentially in bit count.
- **Ignoring parse, decode, and serialize:** conversion steps can take time linear in the entire dataset.
- **Assuming streaming is independent of data size:** streaming reduces concurrently held memory, while total reading time still depends on total bytes.

## Conclusion

When an element's representation size is not fixed, element count \(n\) is no longer sufficient to describe cost. With the \(i\)-th element having length \(b_i\), total data volume depends on \(B=\sum_i b_i\); reading, comparison, hashing, copying, and arithmetic operations can also depend on this length. The word-level RAM model fits values bounded within fixed words, whereas arbitrary-length data must be analyzed in terms of bits, bytes, or total encoded size.

A complete evaluation must account for content, metadata, copies, spare capacity, and buffers, while distinguishing numeric value from representation length. For large or variable data, report both element count and total data size, choose an appropriate cost model, and measure empirically across representative length distributions. Doing so yields more accurate predictions of algorithm time, memory, and scalability.
