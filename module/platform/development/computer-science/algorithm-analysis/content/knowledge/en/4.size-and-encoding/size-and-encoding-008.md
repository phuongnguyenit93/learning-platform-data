# Cost relative to compressed input versus decompressed data

A compressed file can be much smaller than the data it represents. Therefore, when analyzing an algorithm that processes compressed data, counting only the bytes of the input file is not enough. We must distinguish **compressed representation size** from **decompressed data size**, and determine which form the program actually performs its work on.

This distinction directly affects time, memory, and scalability. A program can read a very small input yet have to generate gigabytes of data; conversely, if it only needs to compute a statistic deducible directly from the compressed structure, the program can avoid full decompression.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. The scope of study also combines lower bounds, computational hardness, parallel algorithms, I/O costs, and experimental measurement to evaluate solutions by input scale. This topic connects cost models, size, and encoding: we need to describe separately the costs of reading the representation, decompressing, processing data, and writing output.

## 1. Two sizes of the same data

Let:

- **m** be the length of the compressed representation, measured in bytes or bits.
- **n** be the length of the decompressed data, measured in the same unit.
- **C** be the compressed representation.
- **D** be the data decompressed from **C**.

Size **m** describes the amount of data the program receives in encoded form. Size **n** describes the amount of data the program sees after decompression. These two quantities have a relationship depending on format and content, yet cannot be assumed by default to be equal or in a fixed ratio.

For example, a string of one million **A** characters can be represented by a compressed record describing character **A** and the repeat count. That representation may occupy only a few bytes or tens of bytes depending on how the count is encoded, whereas the decompressed data contains one million characters.

Conversely, incompressible data can have a compressed representation nearly equal to or even larger than the original data due to headers, code tables, and verification metadata. Thus, **m** is not necessarily always smaller than **n**.

### 1.1. Expansion ratio

The level of expansion can be described by the ratio:

\[
\rho=\frac{n}{m},\qquad m>0.
\]

- If \(\rho\) is many times larger than 1, the decompressed data is larger than the compressed representation.
- If \(\rho\) is near 1, the sizes of the two forms are comparable in order.
- If \(\rho\) is less than 1, the compressed representation can be larger than the original data due to format overhead or incompressible data.

The ratio \(\rho\) describes only a concrete input or a specified class of inputs. One should not treat the average compression ratio of a dataset as a guaranteed bound for every file.

### 1.2. Size in bytes and in bits

If a compressed file is **m** bytes long, the representation has \(8m\) bits. If the decompressed data is **n** bytes long, the data has \(8n\) bits. When considering only asymptotic order, converting between bytes and bits merely multiplies size by the constant 8.

Nevertheless, units must be kept consistent when calculating capacity, bandwidth, and memory. For example, the ratio \(n/m\) is meaningless if the numerator is measured in bits while the denominator is measured in bytes without unit conversion.

## 2. Complexity measured relative to which representation?

When the input is compressed, there are at least two ways to ask the question:

1. **Cost relative to compressed representation:** how many resources does the program consume when the encoded input length is **m**?
2. **Cost relative to decompressed data:** how many resources does the program consume when it must process **n** actual bytes or elements?

Both are useful, yet they answer two different questions. In complexity analysis, input size is usually the encoding length that the algorithm receives. For an algorithm operating directly on the compressed form, running time can be expressed as a function of **m** and structural properties of the compressed code. For a program that decompresses and then processes all data, **n** is usually the parameter dominating most of the work.

A general model is:

\[
T(m,n)=T_{\text{read}}(m)+T_{\text{decompress}}(m,n)
+T_{\text{process}}(n)+T_{\text{write}}(r),
\]

where **r** is the output size. Components may overlap in a pipeline; the additive formula represents the case where stages run sequentially. If stages run concurrently, actual time also depends on parallelism, the speed of each stage, and waiting times between them.

One must state clearly whether we are measuring solely the algorithm processing decompressed data or measuring the entire program from reading the compressed file to writing the result. If only the post-decompression processing part is measured, that result must not be used to represent the total time of the application.

## 3. Decompression cost

Decompression turns representation **C** into data **D**. The cost depends on format, decoding algorithm, dictionary size, block structure, and implementation.

For a decompressor that must output all **n** bytes, generating or writing each output byte alone already requires at least:

\[
T_{\text{decompress}}(m,n)=\Omega(n).
\]

This is an output-size lower bound: one cannot fully generate an **n**-byte string without producing or recording the corresponding amount of information. Many practical sequential decompressors take time nearly linear in total input and output size, often described in the form \(O(m+n)\) under specific assumptions about the codec and implementation. This is not a universal upper bound for every format or every decoder.

For example, a decoder may have to read control codes in the compressed file, look up tables or dictionaries, and copy decoded data segments into an output buffer. If a compressed code represents a long repeated segment, the decoder still must produce all the bytes when full output is required.

### 3.1. Format reading and validation cost

Besides decoding content, a program may have to:

- Read headers, version, and configuration information.
- Initialize code tables or dictionaries.
- Read individual blocks and handle block boundaries.
- Verify checksums or integrity codes if the format supports them.
- Handle trailing data, padding, and length metadata.

These costs can be significant for many small files or many small blocks, even if total bytes are not large. When analyzing practical systems, fixed per-file or per-block costs should be separated from costs proportional to byte count.

### 3.2. Full decompression is not always needed

If a task only needs part of the data or a statistic computable directly from the compressed representation, generating all of **D** may not be necessary.

For example, if a format encodes a repeated run using a **(character, count)** pair, the number of characters can be computed by summing the counts. The program can compute the character count without creating the long corresponding string.

However, this approach depends on the structure and semantics of the format. With a general codec, accessing a specific position may require decoding from the beginning or from a nearest recovery point, unless the format has an index or supports random access.

## 4. Processing cost after decompression

Suppose the decompressed data contains **n** elements. If the algorithm must traverse all elements and each element takes constant cost, the processing part takes \(\Theta(n)\) time.

If the algorithm sorts **n** records using a standard comparison algorithm, the processing part usually has a bound of \(O(n\log n)\) comparisons. If keys have variable lengths, the cost of comparing each key must also be counted; not every comparison has constant cost.

When decompressing first and processing afterward, total time can have the form:

\[
T(m,n)=O(m+n)+O(n\log n)
=O(m+n\log n),
\]

if the chosen decompressor runs in \(O(m+n)\) time, the sorting algorithm costs \(O(n\log n)\), and other I/O costs do not dominate. This expression states the assumptions of each stage clearly.

If **n** is larger than **m** by a very high ratio, the processing cost on decompressed data can overwhelm the cost of reading the compressed representation. A small input does not mean a small problem after decoding.

## 5. Example: repeated data encoded with run-length encoding

Consider an illustrative run-length encoding (RLE) format, where each consecutive run of the same character is stored as a pair **(character, repeat_count)**.

For example, the string:

~~~text
AAAAAABBBCC
~~~

can be encoded into:

~~~text
(A, 6), (B, 3), (C, 2)
~~~

Let **k** be the number of encoded runs and **n** be the total number of characters after decompression. Then:

\[
n=\sum_{j=1}^{k}c_j,
\]

where \(c_j\) is the repeat count in the **j**-th run.

### 5.1. Full decompression

If the program must generate the original string, it must write **n** characters. With a direct implementation, decompression time is \(\Theta(k+n)\): reading **k** records and outputting **n** characters. Output memory is \(\Theta(n)\) if storing the entire string.

### 5.2. Computing length without decompression

If only the total character count is needed, the program can read each record and sum the repeat counts:

~~~text
total = 0
for each (symbol, count) in encoded_runs:
    total = total + count
return total
~~~

In the unit model, if each count fits in one machine word, time is \(O(k)\) additions and auxiliary memory is \(O(1)\). The program does not need to generate **n** characters.

If counts have arbitrary length, addition must be analyzed by the bit lengths of each number and intermediate sums. In that case, the bit-cost model applies to the operation of summing counters itself.

### 5.3. Finding the occurrence count of a character

To count occurrences of character **A**, the program simply sums the counts of records having character **A**. In this RLE format, the calculation can be performed in \(O(k)\) record checks without full decompression.

This does not mean every task on compressed data can be done in \(O(k)\). If every character must be output, every sliding window must be checked, or a transformation depending on each decompressed position must be executed, cost can depend directly on **n**.

The RLE example illustrates an important principle: **one can exploit compressed structure to answer a question without reconstructing full data**, but only when the computation is defined over information retained by the compressed representation.

## 6. Example: processing compressed log files

Suppose a system stores logs as compressed files. One file has size **m = 20 MB** yet after decompression has **n = 2 GB** of text data. The program needs to count the number of lines with level **ERROR**.

There are two ways to organize this:

**Approach 1 — Decompress all then count**

1. Read the compressed file.
2. Decompress all 2 GB into memory or a temporary file.
3. Iterate through lines and count matching lines.

If holding the entire text in RAM, decompressed data alone requires about 2 GB, excluding buffers, string structures, and program memory. Time must include both decompression and data traversal.

**Approach 2 — Stream-decompress and count on the fly**

1. Read a block of compressed data.
2. Decode into a block of text.
3. Scan complete lines in the block and update the counter.
4. Keep the incomplete trailing fragment to join with the next block.
5. Repeat until end of file.

If the decompressor supports streaming and counting state needs only constant memory beyond buffers, the program can avoid holding all 2 GB in RAM. Time still must process nearly all decompressed data, yet peak memory can depend only on block size and decompressor state.

The two approaches can produce the same result, yet differ in memory. Streaming does not make the cost of reading and decompressing **n** bytes disappear; it changes how data is stored and when it is processed.

## 7. Memory: full decompression or streaming processing?

Space complexity needs to account for compressed data, decompressed data, buffers, and structures required by the processing algorithm.

### 7.1. Decompressing fully into memory

If the program keeps both the compressed representation and decompressed data simultaneously, memory can have the form:

\[
S=O(m+n+S_{\text{algorithm}}(n)).
\]

If it can decompress to a temporary file and then free the compressed buffer before processing, peak RAM can be lower; in return, the system pays extra storage and I/O costs on the device.

If the post-decompression algorithm needs to store all data, such as sorting a large array in place or building a global index, streaming the decompressor does not automatically reduce algorithm memory to constant.

### 7.2. Streaming processing

With streaming processing, data is decompressed into blocks of size **B**. The program processes the current block and moves to the next. Memory can be described by:

\[
S=O(B+W+S_{\text{state}}),
\]

where **W** is the window or dictionary memory required by the codec, and \(S_{\text{state}}\) is the state memory maintained by processing across blocks.

For example, counting error lines needs only a counter and the incomplete trailing text at the end of a block. However, computing the exact median of all values may require storing a lot of data or using a data structure whose memory grows with the number of elements.

### 7.3. Peak memory and data lifetime

One should not mechanically add up all memory regions if they do not exist simultaneously. Peak memory is the maximum amount of memory used at the same point in time.

A pipeline can reuse buffers after finishing the previous block. Conversely, if a program creates multiple string copies, retains both compressed and decompressed versions, and builds auxiliary data structures, peak memory can be much larger than original data size.

## 8. Algorithms operating directly on compressed representations

There are algorithms that can process compressed structures directly without producing the entire data. This approach is often called compressed-domain processing.

Some examples:

- Counting total length of runs in RLE data by summing counts.
- Computing weighted sums if the compressed representation stores each value and repeat count.
- Skipping a data block if metadata or indices prove that block cannot contain the target result.
- Computing certain statistics over compressed trees or dictionaries when the operation can be executed directly on that structure.

However, direct compressed-domain processing is not always simple. A compressed representation may contain nested references, dictionaries, code tables, or interdependent blocks. To find a piece of data, an algorithm might have to decode a long prefix or multiple related blocks.

Three things must be checked before claiming decompression can be avoided:

1. **Is the needed information present in the compressed representation?** If compression has discarded information, no algorithm can recover that part exactly.
2. **Can the operation be lifted onto the compressed structure?** Can it be computed directly on runs, counts, or indices?
3. **What is the cost of accessing the compressed structure?** A small representation may require decoding many parts or following complex references.

If an equivalent computation on the compressed form cannot be proven, the safe approach is to model decompression cost and output data processing.

## 9. Output and lower bounds by data size

Output size can determine the minimum running time of a program. If a program must write **r** bytes to a file or network, it needs at least \(\Omega(r)\) byte-writing operations in the sequential output model.

This is especially important for compressed data with high expansion potential. A short representation can describe a very long output. If the requirement is to produce the entire output, cost cannot depend solely on the compressed byte count **m**.

For example, an RLE code storing character **A** and repeat count **N** using the binary representation of **N** may have length \(O(\log N)\) bits, while the decompressed string has length **N** characters. Outputting the full string requires \(\Omega(N)\) time and \(\Omega(N)\) output capacity. If the requirement is merely to return the length **N**, the result is small and can be computed from the count field without outputting the string.

Therefore, when analyzing an algorithm on compressed input, state clearly whether it must return:

- All decompressed data.
- A subset of the data.
- An aggregate value such as a count, sum, or extremum.
- A new compressed representation.
- An index or query-supporting structure.

Different output requirements can lead to different lower bounds and suitable algorithms.

## 10. Expansion ratio, worst cases, and resource limits

A specific compressed file may have a small expansion ratio, yet this cannot be generalized as a bound for all inputs without considering the codec and format.

When processing untrusted data or data from multiple sources, resources must be controlled according to decompressed size, because a small file can generate a massive amount of data. Practical measures may include:

- Limiting the total accepted decompressed bytes.
- Limiting the expansion ratio or record count per application policy.
- Limiting memory, time, and nesting depth of structures.
- Validating block sizes, dictionary entry counts, and metadata before large allocations.
- Verifying checksums or integrity if provided by the format.
- Halting processing when a configured resource budget is exceeded.

These limits are part of the program specification. When there is a maximum limit of **N_max** decompressed bytes, time and memory analyses should state clearly that the algorithm is guaranteed only within the input domain meeting that limit. One should not blindly trust the size declared in file headers; the program must track the amount of data actually decoded.

## 11. Comprehensive analysis formulas

A clear presentation separates costs by stage.

### 11.1. Program that decompresses then processes

Suppose:

- Reading **m** bytes costs \(O(m)\).
- The decompressor costs \(O(m+n)\).
- The algorithm processing decompressed data runs in \(T_A(n)\) time.
- Writing **r** output bytes costs \(O(r)\).

When stages execute sequentially:

\[
T(m,n,r)=O(m+n)+T_A(n)+O(r).
\]

If \(T_A(n)=O(n\log n)\) and \(r=O(n)\), we have:

\[
T(m,n,r)=O(m+n\log n).
\]

If only scanning data once, \(T_A(n)=O(n)\), total time is \(O(m+n+r)\). If output is small and the decompressor is linear, one can usually write \(O(m+n)\) for the case \(r=O(n)\).

### 11.2. Program that processes the compressed form directly

If an algorithm can process the compressed structure with a parameter describing the number of blocks or runs **k**, time can be written:

\[
T_{\text{compressed}}=T_C(m,k,\text{structure}).
\]

One cannot automatically replace **n** with **m** in the original algorithm's formula. A new algorithm or a proof is needed showing that operating on the compressed form yields the same result without traversing all expanded data.

### 11.3. When expressing in terms of a single parameter

If a codec guarantees \(n\le f(m)\) for a known function **f**, bounds in **n** can be converted to bounds in **m** via **f**. For example, if format and application limits guarantee \(n=O(m)\), an \(O(n)\) post-decompression algorithm also has an \(O(m)\) bound.

If it is only known that **n** can be exponentially large in **m**, an \(O(n)\) algorithm can take exponential time in representation size. Use the actual limits of the codec or input class; do not assume a fixed compression ratio on your own.

## 12. Common mistakes

- **Using only compressed file size to estimate memory.** A program may have to store decompressed data that is vastly larger.
- **Treating decompression as a free operation.** Decompression must read codes and usually must generate output bytes.
- **Equating compressed byte reads with processed bytes.** One compressed code can represent many data bytes.
- **Ignoring output size.** If all decompressed data must be written, minimum cost depends on output size.
- **Assuming streaming always reduces time complexity.** Streaming mainly reduces the need to store all data; the program may still have to process every byte.
- **Assuming every operation can be done directly on compressed form.** This holds only when the compressed structure retains enough information and the operation can exploit that structure.
- **Using average compression ratio as a worst-case bound.** Ratios depend on content and format.
- **Omitting window memory and decoder state.** Streaming still needs buffers, dictionaries, or windows required by the codec.
- **Failing to distinguish processing time from full pipeline time.** Post-decompression measurements exclude reading and decoding time.

## 13. Procedure for evaluating a program processing compressed data

When analyzing or designing a program, answer in order:

1. **Which format is used?** Identify the codec, block structure, dictionary, and access requirements.
2. **How long is the compressed input?** Define parameter **m**, state its unit, and note whether metadata is included.
3. **How long is the decompressed data?** Define parameter **n**; if unknown beforehand, determine bounds or runtime measurement.
4. **Does the program need full decompression?** Check whether queries or statistics can be computed directly on the compressed form.
5. **How much does each stage cost?** Analyze reading, decompression, processing, writing, and fixed per-file or per-block costs.
6. **What is peak memory?** Consider compressed data, buffers, decompression window, decoded data, and processing structures coexisting simultaneously.
7. **What is the output size?** Output lower bounds may dominate running time.
8. **Are there resource limits?** Specify thresholds for decompressed data, time, memory, and behavior when limits are exceeded.
9. **Do measurements reflect all work?** State clearly at which stage measurement begins and ends.

## 14. Self-check exercises

1. Distinguish **m** and **n** when analyzing a compressed file.
2. Why does fully decompressing **n**-byte data have an \(\Omega(n)\) lower bound?
3. An RLE record contains character **A** and repeat count **N**. Explain why total character count can be computed without creating a string of length **N**.
4. A program decompresses an entire file and then sorts **n** records. If decompression costs \(O(m+n)\) and sorting costs \(O(n\log n)\), what is the total time bound?
5. Why can streaming decompression reduce peak memory yet not eliminate the cost of processing **n** bytes?
6. If a compressed representation is \(O(\log N)\) bits long while full data has **N** characters, what lower bound does outputting the full data have?
7. When can an algorithm be analyzed solely in terms of **m** without a separate parameter **n**?

**Suggested answers**

1. **m** is the compressed representation length; **n** is the decompressed data length. They depend on content and codec, and are not necessarily equal.
2. Because the program must generate or write each output byte if full data is required; having **n** bytes requires at least \(\Omega(n)\) work.
3. One only needs to read the repeat count of each record and sum them. Cost depends on record count and counter bit-length, not on the expanded character count if those characters are not output.
4. \(O(m+n)+O(n\log n)=O(m+n\log n)\).
5. Streaming processes block by block and reuses buffers, so it does not have to hold all data in RAM; however, it still must decode and process the necessary bytes.
6. \(\Omega(N)\) operations or output bytes.
7. When there is a known relationship such as \(n\le f(m)\) guaranteed by format or input bounds, or when the algorithm operates directly on the compressed form and has an analysis in terms of the compressed structure.

## 15. Key takeaways

Analyzing compressed data must distinguish representation size **m**, decompressed size **n**, and output size **r**. If a program decompresses fully and then processes, total cost comprises reading the representation, decompressing, processing, and writing results. If the compressed structure can be exploited to compute directly, cost may depend on the size and structure of the compressed code instead of all expanded data.

Streaming decompression usually helps reduce peak memory by processing block by block, yet does not eliminate lower bounds based on the amount of data that must actually be read, decoded, or output. When evaluating a solution, state clearly the size parameters, codec, output requirements, memory organization, and resource limits; thereby conclusions on time and memory reflect the actual work the program must perform.
