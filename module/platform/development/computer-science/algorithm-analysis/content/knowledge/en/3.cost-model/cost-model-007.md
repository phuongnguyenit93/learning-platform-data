# Reading input, writing output, and non-negligible I/O costs

When analyzing an algorithm, we often focus on the number of comparisons, additions, or loop iterations. Yet a real program must also receive data, convert data into a form the algorithm understands, generate results, and send results to where they are needed. With large files, databases, or network services, reading and writing time can account for most of the running time.

Therefore, the cost model must specify clearly how input and output data are accounted for. Some problems force an algorithm to read a certain amount of data to distinguish input cases; some problems force it to write out a certain amount of results. These are lower bounds arising from problem requirements, which cannot be eliminated merely by optimizing computation loops.

This lesson belongs to the **Cost Models** chapter of the course on analyzing algorithm correctness, time, and memory. After this lesson, learners can:

- Distinguish computation cost from costs of reading, parsing, writing, and transferring data.
- Determine input and output sizes in elements, words, bytes, or blocks.
- Explain when reading the entire input or writing the entire output creates a lower bound.
- Use the I/O model to estimate the number of block transfers between internal memory and storage devices.
- Analyze algorithms in terms of both input size and output size, especially for output-generating algorithms.
- Choose suitable measurement approaches when implementing with streaming, buffering, or multi-stage pipelines.

## 1. A program does more work than the main computation

A program processing text files typically performs the following tasks:

1. Read bytes from a file or device.
2. Decode bytes into characters according to a character encoding.
3. Split characters into lines, fields, or records.
4. Convert text data into typed values and validate correctness.
5. Execute the algorithm on the parsed data.
6. Convert results into a storable or transmittable format.
7. Write data to a file, device, or network connection.

If we only count operations in step 5, we are analyzing one part of the program. That analysis remains useful when the goal is comparing algorithmic cores and inputs are assumed to reside already in memory. However, it does not necessarily predict the time of the entire application accurately.

Consider a program that reads one million numbers from a file, computes their sum, and prints a single number. The summation part has exactly one addition for each number after the first. Yet before adding, the program must fetch data from the file and convert characters into numbers; afterward it must write the result. If the file resides on a slow storage device or the input format is complex, those tasks can dominate running time.

A general model can split cost into:

\[
T_{\text{total}} =
T_{\text{read}}+
T_{\text{parse}}+
T_{\text{compute}}+
T_{\text{encode}}+
T_{\text{write}}
\]

This expression describes the case where stages are executed sequentially. If reading, computing, and writing are overlapped via pipelining or executed in parallel, wall-clock time can be close to the time of the slowest stage plus startup and teardown overhead, rather than the simple sum of all durations. Therefore, when using the formula, state the execution mode clearly.

## 2. Measuring input and output size

The symbol \(n\) usually denotes the number of input elements, yet element count does not always reflect the amount of data to transfer. One record might consist of just a small integer, or it might contain a text passage thousands of characters long. Thus, parameters matching the data representation must be chosen.

| Parameter | Unit | Used when |
|---|---|---|
| \(n\) | Elements or records | Each element has relatively fixed size |
| \(N\) | Bytes | Data has variable length or transfer volume must be measured |
| \(w\) | Machine words | Word-based RAM or I/O models |
| \(B\) | Elements or bytes in one block | Analyzing block-based data transfer |
| \(m\) | Output elements | Result consists of a set of elements to emit |
| \(M_{\text{out}}\) | Output bytes | Result has variable encoding size |

One should distinguish logical size from physical size. For example, a file with \(n\) records might occupy \(N\) bytes; after compression, it takes only \(N_c\) bytes. The algorithm may have to read \(N_c\) bytes from the device, decompress into logical data corresponding to \(N\) bytes, and then process \(n\) records. Transfer, decompression, and processing costs have different parameters.

Output size also needs to be described separately. An algorithm may take \(n\) elements yet return only one value, or return all \(n\) elements, or return \(m\) results matching a filter condition. Notation \(T(n)\) sometimes hides this difference; in output-dependent problems, using \(T(n,m)\) or \(T(n,M_{\text{out}})\) is clearer.

## 3. When must the input be read?

An algorithm does not always need to read every element. If the request only asks for the first element, it can stop after one access. If data already has an index or pre-built summary, a query might read only a small fraction of the data. However, when the answer can change depending on any uninspected element, the algorithm must gather enough information to rule out that possibility.

### 3.1. Lower bound from having to observe data

Consider the problem of finding the maximum value in an unordered array of \(n\) numbers. If the algorithm has not read some element, we can construct two inputs identical at every read position yet differing at the unread position: one input places a small value there, while the other places a value larger than everything seen so far. The two inputs produce different maximum results, while the algorithm lacks information to distinguish them.

Therefore, in an element-by-element input-access model without auxiliary information, an exact maximum-finding algorithm must inspect every element in the worst case. It needs at least \(\Omega(n)\) element reads or observations. With comparisons, at least \(n-1\) comparisons are also needed to determine the maximum element in the comparison model.

This argument is often called an adversary argument: if the algorithm skips a position, we choose the value at that position so the answer changes without the algorithm detecting it. The lower bound stems from the information required by the problem, independent of how loops are written.

The \(\Omega(n)\) bound must not be applied mechanically to every query. When searching for a value in an unordered array, the best case can stop at the first element; yet the worst case still must inspect up to \(n\) elements. If a pre-built hash table or index exists, a query may not need to scan the whole array. In that case, the cost of building and storing the index must also be counted if within the evaluation scope.

### 3.2. Reading all data and streaming

For problems requiring sum, average, maximum, or counting records matching a condition, if every record can affect the result then all data usually must be read. One can process sequentially and keep only a few accumulator variables, instead of loading the entire file into RAM.

For example, to sum \(n\) numbers, an algorithm can maintain a running sum variable and read numbers one by one. Auxiliary memory needs only \(O(1)\) machine words (ignoring fixed I/O buffers), yet the amount of data that must be read remains \(\Theta(n)\) elements. Saving memory does not make input-reading cost disappear.

A data stream can also be infinite. In that case, the program can continue processing elements one by one and updating intermediate results, yet cannot claim to have computed the sum of the whole stream if the stream has no end signal or finite stopping condition.

## 4. Output writing cost and lower bounds by output size

If the problem requires explicitly outputting \(m\) elements, the program must generate and write at least the amount of information corresponding to \(m\) elements. In a model where each output element takes a fixed number of words, the cost of outputting results has a lower bound of \(\Omega(m)\) words. If output is encoded into \(M_{\text{out}}\) bytes, at least \(M_{\text{out}}\) bytes must be emitted through the chosen output interface.

For example, an algorithm takes a list of \(n\) numbers and must print all numbers in ascending order. Even if computation could somehow produce the order in fewer operations, it still must output \(n\) numbers. Thus, total time has a linear lower bound in output size.

This is why many algorithms are described using **output-sensitive complexity**. If we must find all \(m\) occurrences of a pattern in a text of length \(n\), an algorithm must spend at least \(\Omega(m)\) time just to report the \(m\) positions, even if finding those positions is very efficient. Cost is often expressed in the form \(O(f(n)+m)\), where \(f(n)\) is the search work and \(m\) is the number of results to output.

Not every output with \(m\) items requires \(m\) physical data units. If the interface allows compressed representations, a repeated sequence might be described by one value and a repetition count. Then the lower bound must be based on the size of the required output representation, not simply on the logical item count. State the result format required by the problem clearly.

## 5. Block-based I/O model

When data is larger than main memory, data transfer cost between internal memory and storage devices is often more important than CPU operation counts. The block-based I/O model (also called the external-memory model) describes data transfer between two storage levels:

- Internal memory has limited capacity of \(M\) elements or words.
- Each transfer between internal and external memory moves a block of at most \(B\) elements.
- Reading or writing one block is counted as one I/O operation.

If \(N\) elements are stored contiguously, sequentially reading all the data requires:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

block reads when \(N>0\); if \(N=0\), no read is needed. Thus, for \(N>0\), the number of I/O operations is \(\Theta(1+N/B)\). If both reading and writing an amount of data of size \(N\) are performed, sequential I/Os remain of order \(\Theta(1+N/B)\), with a constant factor reflecting two passes.

For example, if each block holds 4,096 records and a file has 1,000,000 records, the number of block reads is:

\[
\left\lceil\frac{1.000.000}{4.096}\right\rceil=245
\]

The algorithm still processes one million records, yet the device can transfer them in roughly 245 block I/Os. The two metrics describe two different levels: elements processed and block transfers.

### 5.1. Sequential scan vs. random access

Sequential scanning exploits the fact that consecutive elements lie in the same or consecutive blocks. If data is laid out contiguously, reading \(N\) elements costs roughly \(N/B\) I/Os.

Random access may require one I/O for each accessed block. If each access lands in a different block, reading \(k\) elements can take up to \(k\) I/Os, even when \(k\) is much smaller than the total number of elements. Thus, two algorithms with the same logical access count can have vastly different I/O costs depending on access patterns.

### 5.2. Role of internal memory

Internal memory capacity \(M\) affects the ability to batch operations into one scan, sort in memory, or process in batches. If all data fits in RAM, the algorithm may only need to read input once, then perform most work in memory. If data is larger than RAM, the algorithm may need multiple intermediate read/write passes.

The I/O model does not replace the RAM model. A complete analysis can report both CPU operation counts and I/O counts. For storage-bound applications, I/O count is often the more decisive metric.

## 6. Example: filtering records from a large file

Suppose a file has \(n\) records, each taking \(s\) bytes on average. We need to output every record satisfying a condition, and there are \(m\) matching records. Sequential-scan algorithm:

~~~text
Filter(input, output):
    while còn_bản_ghi(input):
        record = đọc_bản_ghi(input)
        if predicate(record):
            ghi_bản_ghi(output, record)
~~~

Assume each condition check costs \(O(1)\), records have fixed size, and results are written explicitly. Then:

- Number of records to read: \(n\).
- Number of condition checks: \(n\).
- Number of records to write: \(m\).
- Input bytes approximately \(ns\); output bytes approximately \(ms\).

In the RAM model, processing and copying records costs \(O(n+m)=O(n)\), since \(m\leq n\). In the I/O model with read blocks holding \(B_{\text{in}}\) records and write blocks holding \(B_{\text{out}}\) records, sequential I/Os have the form:

\[
O\left(
1+\frac{n}{B_{\text{in}}}
+\frac{m}{B_{\text{out}}}
\right)
\]

When \(n>0\), scanning the entire file creates a lower bound of \(\Omega(n/B_{\text{in}})\) block reads. If all \(m\) records must be written, output creates an additional lower bound of \(\Omega(m/B_{\text{out}})\) block writes when \(m>0\). These bounds rely on block-wise sequential reading and writing assumptions.

If only 10 records match in a one-million-record file, the algorithm still must scan one million records when there is no index or auxiliary information. A small output record count reduces writing cost, yet does not reduce the amount of input to read in a sequential-scan design.

If the filter condition depends only on an indexed field, a query can directly access relevant regions and avoid scanning the whole file. However, when comparing two approaches, one must account for the costs of creating, updating, and storing the index, as well as random-access costs.

## 7. Parsing and encoding costs

Reading bytes does not mean data is ready for the algorithm. Input in CSV, JSON, XML, or text formats may require:

- Finding line, field, and delimiter boundaries.
- Decoding multi-byte characters.
- Converting strings into numbers or structured data types.
- Validating syntax, types, value ranges, and constraints.
- Allocating objects or data structures to store parsed results.

These steps carry CPU and memory costs. For text data totaling \(N\) bytes, a parser must read the relevant bytes; many parsers take linear time in \(N\) if each byte is processed a constant number of times. However, allocation overhead, long-string handling, big-number checking, or building object trees can substantially increase constants and memory usage.

Conversely, when writing data, the program may have to convert internal values to text, encode characters, and add delimiters, brackets, or formatting information. Pretty-printing, compression, and encryption can increase CPU cost even when the final byte count decreases.

Therefore, for data-processing applications, one can measure separately:

| Stage | Measurable quantity |
|---|---|
| Reading | Bytes, records, or blocks read |
| Parsing | Bytes parsed, field count, objects created |
| Computation | Primitive operations or step count |
| Encoding | Elements and bytes generated |
| Writing | Bytes, records, or blocks written |

Separating stages helps identify bottlenecks. If the CPU spends most time parsing, optimizing additions in the algorithmic core may produce no noticeable change in total program time.

## 8. Buffering, data streams, and latency

Buffering batches many small read or write operations into larger transfers. For example, instead of sending one byte at a time through the operating system, a library can accumulate data into a memory region and write an entire block. This reduces system calls and leverages sequential transfer.

Buffering changes how I/O is performed, yet does not erase the amount of data that must be transferred. If output has \(N\) bytes, ultimately \(N\) bytes must still move across the output interface, unless the format or output requirements change. Buffering primarily reduces per-call fixed overhead and helps devices operate more efficiently.

For storage devices or network services, distinguish **latency** and **bandwidth**:

- Latency is the waiting time for a request or transfer to begin producing results.
- Bandwidth is the amount of data transferable per unit of time.

If transferring \(N\) bytes over a connection with effective bandwidth \(R\) bytes/second, ideal transfer time cannot be smaller than roughly \(N/R\), excluding latency, protocol overhead, congestion, and endpoint processing. Many sends of small packets can take much longer than a few sends of large packets due to paying repeated latency.

With a pipeline having read, compute, and write stages, multiple stages can operate concurrently on different data batches. Once the pipeline is full, long-term processing rate is typically limited by the stage with the lowest throughput. However, completion time for a single batch still includes traversal across stages and pipeline startup/teardown time.

## 9. What lower bounds can reading and writing create?

When arguing about lower bounds, start from the specification and access model:

**Input-reading lower bound.** If every element can alter the answer and there is no index, summary, or reliable auxiliary information, the algorithm may have to observe every element. Then there is a lower bound of \(\Omega(n)\) element reads, or \(\Omega(N/B)\) block reads in a sequential I/O model.

**Output-writing lower bound.** If explicitly outputting \(m\) elements is required, the algorithm needs at least \(\Omega(m)\) element-output operations or \(\Omega(M_{\text{out}})\) transmitted bytes under the specified format. This bound exists even if computing the result is nearly free.

**Data-transfer lower bound.** For a data chunk of \(N\) bytes that must move across an interface with finite bandwidth \(R\), transfer time cannot be less than \(N/R\) in an ideal continuous transfer model. If there are \(k\) independent requests, each incurring latency \(L\), latency cost can form a component of size \(kL\), depending on overlap capability.

These lower bounds can add or combine depending on the execution model. If reading and writing must occur sequentially, both stages contribute to time. If hardware permits overlap, the wall-clock time bound may be dominated by the slower stage. Do not add two independent time bounds mechanically when stages can run concurrently.

## 10. How to report costs clearly

An analysis report for a data-processing algorithm should state:

1. How many elements, records, or bytes the input has; whether sizes are fixed or variable?
2. Must the algorithm read all data, or can it stop early or access via an index?
3. How many elements and how many bytes the output has; must each element be emitted explicitly?
4. Is the model used RAM, bit model, block I/O model, or network model?
5. Where are parsing, encoding, allocation, and data transfer costs accounted for?
6. Are reading, computing, and writing executed sequentially or can they overlap?
7. Which lower bounds arise from mandatory requirements of the problem?

For example, instead of merely writing "the algorithm runs in \(O(n)\)", one can report: "The algorithm sequentially scans \(n\) records, performs \(O(1)\) work per record, and outputs \(m\) matching records. CPU time is \(O(n+m)\); sequential I/O count is \(O(1+n/B_{\text{in}}+m/B_{\text{out}})\). With no index, in the general case all \(n\) records must be read." This description tells the reader exactly which costs have been counted.

## 11. Practice exercises

**Exercise 1.** A program reads a file of \(n\) integers, computes the maximum value, and prints only one number. Assume the file has no index and any number could be the maximum. State the lower bounds on the number of elements to read and the number of output elements.

**Suggested answer:** In the general case, all \(n\) numbers must be read because any unread number could be larger than those seen so far. The read lower bound is \(\Omega(n)\) elements. Only one maximum value must be printed, so the output part needs \(\Omega(1)\) output elements. If integers have variable length, byte counts must also be considered.

**Exercise 2.** A program filters \(n\) records and outputs \(m\) matching records. Each read block holds \(B_{\text{in}}\) records, and each write block holds \(B_{\text{out}}\) records. Write an upper-bound expression for the number of I/O operations when reading and writing sequentially.

**Suggested answer:** The number of reads is \(O(1+n/B_{\text{in}})\), and the number of writes is \(O(1+m/B_{\text{out}})\) when considering non-empty data separately. Total I/Os have the form \(O(1+n/B_{\text{in}}+m/B_{\text{out}})\). If input or output is empty, the corresponding part is 0; the constant terms are understood according to how empty files are handled.

**Exercise 3.** A program sends 10,000 small messages over a network. Why can batching them reduce time even though total bytes remain unchanged?

**Suggested answer:** Sending each message individually may incur latency and protocol overhead for every send. Batching many messages together reduces the number of requests, thereby reducing fixed overhead and utilizing bandwidth better. The total bytes still must be transmitted, so the time portion due to finite bandwidth does not disappear on its own.

## Conclusion

Reading input and writing output are parts of algorithm cost when the analysis scope covers the entire data flow. If the answer depends on every element, observing data creates a read lower bound; if an explicit result must be emitted, result size creates a write lower bound. The RAM model, block I/O model, and network transfer model measure different resources. By clearly stating input size, output size, access assumptions, and how stages execute, we can properly assess an algorithm's limits and identify which portion of cost truly needs optimization.
