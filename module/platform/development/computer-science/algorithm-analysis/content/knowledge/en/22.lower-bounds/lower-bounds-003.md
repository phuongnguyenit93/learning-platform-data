# Input-reading and output-writing lower bounds

*Chapter: Lower Bounds*

An algorithm cannot process information it has not received, nor can it produce an explicit result without spending time writing that result. Therefore, input data size and output size create fundamental lower bounds on execution time. These bounds are commonly called the **input-reading lower bound** and the **output-writing lower bound**.

If the input has \(N\) independent data units that must be examined in the worst case, the algorithm must read \(\Omega(N)\) units. If the result requires explicitly outputting \(K\) units, the algorithm must perform \(\Omega(K)\) output operations. In a model counting cost by the number of read and written units, these two parts of work give the bound:

\[
T(N,K)=\Omega(N+K)
\]

when both reading all \(N\) units and writing all \(K\) units are mandatory. The "mandatory" condition must be proved for the specific problem; not every algorithm must read the entire input or produce linear-sized output.

For example, computing the exact sum of \(N\) arbitrary numbers requires examining every number, yet only needs to output one sum value. Conversely, filtering an array may require reading every element and outputting \(K\) elements satisfying the condition. If the result is represented by a compressed description or an implicit structure, the writing bound must be computed according to the representation size actually required.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Reading and writing bounds help identify the portion of cost that cannot be eliminated even if the algorithm has optimized internal computations.

## 1. Input and output sizes

Before stating a lower bound, one must clearly specify the size being measured.

Let:

- \(N\): number of input records, elements, or data items.
- \(L\): input length in bits.
- \(W\): number of bits in a machine word.
- \(K\): number of explicitly written output items.
- \(B_{\text{out}}\): output length in bits.

These quantities are not necessarily equal. An input of \(N\) integers, each occupying \(W\) bits, has encoding length approximately \(NW\) bits. An output of \(K\) indices may need \(K\lceil\log_2N\rceil\) bits if each index is written using a fixed binary representation.

In the bit model, reading a bit or writing a bit is a basic unit. In the word-RAM model, one read or write of a \(W\)-bit word is usually counted as \(O(1)\). Therefore:

\[
\text{reading }L\text{ bits}\quad\Rightarrow\quad
\Omega(L)\text{ bit operations}
\]

and if each access reads \(W\) bits:

\[
\Omega\left(\left\lceil\frac LW\right\rceil\right)
\text{ word reads}.
\]

When reporting complexity, state the unit being used. The phrase "must read \(N\) data items" can mean \(N\) records, \(N\) machine words, or \(N\) bits; the three measures can differ by a factor and even by input parameters.

## 2. Input-reading lower bound: intuition

Suppose the correct result depends on every input element. If an algorithm skips an element, there can exist two inputs that are identical at every read position yet differ at the skipped position, and those two inputs require two different results.

The algorithm cannot distinguish these two inputs because its observations are identical. Therefore, it cannot always answer correctly for both.

This is the idea of an **adversary** or **indistinguishability** proof (two indistinguishable inputs):

1. Suppose the algorithm has not read a position \(i\).
2. Keep all data observed by the algorithm unchanged.
3. Construct two valid inputs differing only at position \(i\).
4. Choose them so that their correct answers differ.
5. Because the algorithm has the same observation history, it must produce the same result on both.
6. At least one result will be wrong.

If the algorithm must always be correct, it is forced to read position \(i\). When the argument applies to every position, we obtain a linear reading lower bound.

## 3. Proving the reading lower bound for summation

Given an input of \(N\) arbitrary integers:

\[
A=(a_1,a_2,\ldots,a_N).
\]

We are required to compute the exact sum:

\[
S(A)=\sum_{i=1}^{N}a_i.
\]

Suppose an algorithm does not read element \(a_j\). Consider two inputs:

\[
A=(a_1,\ldots,a_j,\ldots,a_N)
\]

and:

\[
A'=(a_1,\ldots,a_j+1,\ldots,a_N).
\]

Every element read by the algorithm is identical on \(A\) and \(A'\). Because \(a_j\) has not been read, the algorithm has the same execution history and must return the same result.

However:

\[
S(A')=S(A)+1.
\]

The two answers differ, so the algorithm cannot be correct on both. This contradicts the requirement of computing the exact sum for all inputs.

Since the argument holds for every \(j\), the algorithm must read all \(N\) elements in the worst case:

\[
\boxed{T_{\text{read}}(N)=\Omega(N).}
\]

The output is only a single sum, so the output-writing lower bound can be \(O(1)\) machine words if the sum fits in one word; that does not reduce the \(\Omega(N)\) reading bound.

## 4. Proving the reading lower bound for finding the maximum value

Given \(N\) arbitrary numbers and required to find the maximum value:

\[
\max(a_1,\ldots,a_N).
\]

If the algorithm does not read \(a_j\), an adversary can set \(a_j\) larger than every observed element. The new input has the same observation history, yet its maximum value differs from the input the algorithm is assuming.

Therefore, in the worst case, the algorithm must read all \(N\) elements:

\[
T_{\text{read}}(N)=\Omega(N).
\]

In the comparison model, there is also a stronger lower bound for the number of comparisons. Each non-maximum element needs to lose at least one comparison to be eliminated from being a maximum candidate. One comparison can only prove that one of the two elements is not the maximum. Thus at least:

\[
\boxed{N-1\text{ comparisons}}
\]

are required.

The reading bound and the comparison bound are two different arguments. An algorithm can read the data in a single scan and use exactly \(N-1\) comparisons, achieving both bounds.

## 5. Reading lower bound for checking if an element satisfies a condition

Consider an array of \(N\) elements and the question: does there exist an element satisfying predicate \(P(x)\)?

If no element satisfies the condition, an exact algorithm must check all elements before concluding non-existence.

An adversary can keep all read elements in a state not satisfying the condition. If the algorithm stops before reading a position, the adversary places an element satisfying the condition at that position. Then the answer changes from NO to YES, yet the algorithm cannot distinguish the two inputs.

Therefore, the case with no element satisfying the condition can force:

\[
\Omega(N)\text{ reads}.
\]

If an element satisfying the condition appears near the beginning of the array, linear search can stop early. That improves cost on some inputs, but does not change the worst case.

## 6. The reading lower bound depends on problem information

It is not true that whenever an input has \(N\) elements, every algorithm must read \(N\) elements.

For example:

- If the input is promised to be sorted, binary search only needs \(O(\log N)\) element accesses.
- If the problem only asks for the last element and the last position is known, reading only one element may suffice.
- If an index has been built beforehand, a query may only read the index and a few relevant records.
- If the input is guaranteed to have special structure, many elements may be deduced from others.

Therefore, a reading lower bound must rely on the **class of valid inputs** and the information the algorithm is permitted to use. A proof for arbitrary inputs does not automatically apply to sorted inputs, indexed inputs, or inputs satisfying a stronger promise.

## 7. Inputs can be accessed randomly or sequentially

The access model affects how the bound is expressed:

**Sequential access:** the algorithm reads data in order. If it needs to examine the entire stream, it must consume \(N\) items.

**Random access:** the algorithm can request any position. The reading bound can count the number of positions or words accessed; reading in order is not necessarily required.

**Indexed access:** an auxiliary structure can help locate the region to read. In that case, index construction and storage cost must be counted, or it must be stated that the index is already available.

An \(\Omega(N)\) bound on the number of items that must be observed does not necessarily mean reading sequentially. It states that in the worst case, the number of data items needing access is linear.

## 8. Output-writing lower bound

Suppose the output must explicitly contain \(K\) items:

\[
Y=(y_1,y_2,\ldots,y_K).
\]

If the interface requires writing each item to a stream or a separate output memory region, each item must be output at least once. Therefore:

\[
\boxed{T_{\text{write}}(K)=\Omega(K).}
\]

If each item needs \(b\) bits to represent and the output has total length \(B_{\text{out}}\) bits, the bound in the bit model is:

\[
T_{\text{write}}=\Omega(B_{\text{out}}).
\]

In the word-RAM model, if each item occupies one word:

\[
T_{\text{write}}=\Omega(K)
\]

word writes.

This is a bound from representation size. It does not depend on how the algorithm found the result; if an explicit list must be output, writing the list still requires time proportional to its length.

## 9. Example: copying an output sequence

Given a sequence of \(K\) elements to be sent to a file or an output stream. If each element is encoded as one machine word, the algorithm must write at least \(K\) words:

\[
T_{\text{write}}(K)=\Omega(K).
\]

Even if the sequence is already in memory and needs no further computation, transmitting or writing the entire sequence still has cost linear in the number of elements.

If each element is a string of variable length, counting the number of elements is not enough. Let the total number of characters or bytes that must be output be \(B_{\text{out}}\); the writing bound must be calculated in terms of \(B_{\text{out}}\).

## 10. Explicit output and implicit output

The writing bound depends on the output interface.

**Explicit output:** the algorithm must list all elements, indices, or edges. The writing bound is proportional to the number of items or bits output.

**Implicit output:** the algorithm is allowed to return a structure describing the result without expanding it fully. In that case, the writing bound applies to the size of the description, not the size of the result if expanded.

For example, the set of all integers from 1 to \(N\) can be described by the interval pair \([1,N]\), needing only \(O(\log N)\) bits for the two endpoints instead of outputting \(N\) numbers. But if the caller requires the full list, expansion still takes \(\Omega(N)\) output items.

Similarly, a tree can be represented by a pointer to an existing structure, by a node-sharing DAG, or by a full list of nodes. Writing bounds differ depending on representation and output contract.

## 11. Output can be shorter than the processed data

A large input can produce a very small output:

- Summing \(N\) numbers: read \(N\) numbers, output one number.
- Finding the maximum value: read \(N\) numbers, output one value.
- Checking whether an array is ascending: read the necessary elements, output one YES/NO bit.
- Counting elements satisfying a condition: read \(N\) elements, output one count.

In these problems, the reading bound can be \(\Omega(N)\) while the writing bound is only \(O(1)\) machine words or \(O(\log N)\) bits for a count.

One must not deduce that the reading bound and writing bound are always of the same order.

## 12. Example: filtering elements by a condition

Given array \(A\) of \(N\) elements. Output all elements satisfying \(P(x)\), preserving order. Let \(K\) be the number of elements satisfying the condition.

In the worst case, the algorithm must inspect all elements to determine which elements are kept:

\[
T_{\text{read}}(N)=\Omega(N).
\]

The explicit output has \(K\) elements, so:

\[
T_{\text{write}}(K)=\Omega(K).
\]

Therefore:

\[
\boxed{T(N,K)=\Omega(N+K)}
\]

in a model counting reads and writes separately. An algorithm scanning the array, checking each element, and writing qualifying elements can run in \(O(N+K)\), thus achieving this lower bound.

If the output is overwritten onto the input array itself, the write model may differ. One must distinguish the number of elements written to a separate stream from the number of cells actually modified in memory.

## 13. Example: merging two sorted sequences

Given two sorted sequences of lengths \(N\) and \(M\). Output the merged sorted sequence of \(N+M\) elements.

If the output is explicit, we must output all:

\[
K=N+M
\]

elements, so the writing bound is:

\[
\Omega(N+M).
\]

In the general case, every input element can affect the order or content of the output, so the merging algorithm must read all elements:

\[
\Omega(N+M)
\]

reads.

The standard merge algorithm uses two pointers, taking the next smaller element at each step, reading each element once and writing each element once. Total time:

\[
O(N+M),
\]

achieving the read/write lower bound.

## 14. Combining reading and writing bounds

Suppose a problem has the properties:

1. In the worst case, all \(N\) input items must be observed.
2. The result must explicitly output \(K\) items.
3. Each read or write of an item costs at least one unit in the considered model.

Then the number of read operations is at least \(N\), and the number of write operations is at least \(K\). If the model counts the total number of read and write operations:

\[
\boxed{T(N,K)=\Omega(N+K).}
\]

If the system can read and write concurrently using independent parallel resources, the elapsed time bound can be:

\[
T_{\text{elapsed}}\ge
\Omega(\max\{N,K\})
\]

instead of adding the two amounts of work. Therefore, one must distinguish **total work** from **elapsed time** in parallel models.

In a sequential I/O model, reads and writes use the same stream or same device, so total block transfers are usually additive. In a pipelined model or one with separate devices, time can be bounded by the larger component, plus startup and synchronization latency.

## 15. Lower bounds in bit and word-RAM models

Suppose the input has \(L\) bits and the output has \(B_{\text{out}}\) bits.

In the bit model, if every input bit is needed and every output bit must be generated:

\[
T(L,B_{\text{out}})
=\Omega(L+B_{\text{out}}).
\]

In word-RAM with \(W\)-bit words:

\[
T(L,B_{\text{out}})
=\Omega\left(
\left\lceil\frac LW\right\rceil+
\left\lceil\frac{B_{\text{out}}}{W}\right\rceil
\right)
\]

word accesses, if reads/writes are counted by words and data is appropriately aligned. If an operation must process integers longer than one word, arithmetic operation cost must also be counted by words or bits.

An algorithm may have \(O(N)\) word-RAM operations yet not have \(O(N)\) bit time if the numbers have bit length growing with \(N\). Read/write bounds are part of arithmetic complexity analysis.

## 16. I/O bounds in the external-memory model

For data larger than main memory, we usually use the I/O model:

- \(M\): internal memory capacity, in elements or words.
- \(B\): number of elements in an I/O block.
- \(N\): number of input elements.
- \(K\): number of explicit output elements.

One read or write of a block costs one block transfer. If the entire input must be read sequentially, the number of block reads is at least approximately:

\[
\Omega\left(\left\lceil\frac NB\right\rceil\right).
\]

If \(K\) elements must be explicitly output:

\[
\Omega\left(\left\lceil\frac KB\right\rceil\right)
\]

block writes.

When both reading and writing are mandatory on the same sequential I/O device, total block transfers have the bound:

\[
\Omega\left(
\left\lceil\frac NB\right\rceil+
\left\lceil\frac KB\right\rceil
\right).
\]

This is the data-transfer bound. An algorithm may also need additional I/Os for partitioning, merging, or random access.

## 17. Compressed inputs and decompression cost

If the input is compressed, one must distinguish:

- \(L_c\): length of the compressed representation.
- \(L_u\): length after decompression.

Reading the entire compressed file requires \(\Omega(L_c)\) bits of I/O. If the algorithm must inspect the decompressed content and the decompressor must produce the entire data, processing cost can depend on \(L_u\).

One must not automatically assert that \(L_u\) bits must be read from the device, because that data does not reside in the compressed file. The physical I/O bound applies to \(L_c\), while computation or memory bounds may depend on the decompressed data volume.

An algorithm may process the compressed representation directly without full expansion. In that case, the bound must be based on the information actually read and the work needed to solve the problem on that representation.

## 18. Preprocessing, indexing, and multiple queries

A reading bound for a single query can decrease if data has already been preprocessed.

Suppose an index \(I\) is built from data \(D\):

- Preprocessing cost: \(P(N)\).
- Index size: \(S_I(N)\).
- Cost per query: \(Q(N)\).
- Number of queries: \(q\).

Total lifecycle cost:

\[
T_{\text{total}}=P(N)+qQ(N).
\]

If the index is already available and construction cost was paid by another stage, the current query does not need to read all \(N\) original elements. But if evaluating the whole system, both preprocessing and index storage must be counted.

When \(q\) is large, preprocessing cost can be amortized over many queries. This is a trade-off between index construction cost, memory, and query time.

## 19. Reading bounds in randomized algorithms

Randomization does not automatically eliminate reading bounds.

If an algorithm must answer correctly for every input and every random outcome, the two-indistinguishable-inputs argument still applies to each sequence of random choices.

For randomized algorithms with bounded error probability, the reading bound may need a probabilistic argument. For example, consider the OR problem on \(N\) bits:

\[
OR(x)=x_1\lor x_2\lor\cdots\lor x_N.
\]

To distinguish an all-zero input from an input with exactly one 1-bit at an arbitrary position, an algorithm sampling \(q\) positions uniformly without replacement detects the 1-bit with probability only \(q/N\). To achieve detection probability at least \(2/3\), we need:

\[
\frac qN\ge\frac23
\quad\Rightarrow\quad
q\ge\frac{2N}{3}.
\]

This example shows that even random sampling needs to read a linear number of positions to guarantee constant success probability on an input having one 1-bit at an unknown position. For a general randomized algorithm model, the input distribution and error level must be stated precisely to prove the bound.

## 20. Reading and output bounds when early stopping is possible

Some algorithms can stop early when finding a witness:

- Finding an element satisfying a condition can stop upon encountering the first element.
- Checking an existential statement can stop upon finding a YES witness.
- Checking a universal statement can stop upon finding a counterexample.

However, the branch with no early witness usually must inspect all data. Thus one must distinguish:

- Best-case: number of items that must be read on a favorable input.
- Average-case: expected number of items read under an input distribution.
- Worst-case: maximum number of items read over all valid inputs.

A worst-case lower bound \(\Omega(N)\) does not say every run reads all \(N\) items. It says there exists an input forcing the algorithm to do at least that amount of work.

## 21. Writing bounds when results are updated in place

If an algorithm modifies the input array directly, "writing the result" may not be equivalent to outputting \(K\) elements to a separate stream.

For example:

- If the array is already sorted, the algorithm may not need to change any cell.
- If the array needs reversing, many cells must be swapped or rewritten.
- If the result is just one index, only one word may need to be written.
- If the API returns an iterator or view, it can describe the sequence without copying every element.

The output contract determines the writing bound. If the user requires an independent explicit copy, full content must be generated. If the user accepts a view referencing the original data, view creation cost can be smaller, but the original data must remain valid throughout usage.

## 22. Output-sensitive complexity

An algorithm can be analyzed in terms of both input size and output size:

\[
T(N,K).
\]

A common bound is:

\[
T(N,K)=O(N+K).
\]

Here \(N\) is the amount of data to inspect and \(K\) is the amount of output to write. The corresponding lower bound can be:

\[
T(N,K)=\Omega(N+K)
\]

if the problem forces reading every item and outputting every explicit result.

Examples:

| Problem | Reading work | Output size |
|---|---:|---:|
| Summing an array | \(N\) numbers | 1 number |
| Filtering elements | \(N\) elements | \(K\) elements |
| Merging two sequences | \(N+M\) elements | \(N+M\) elements |
| Listing all edges | May need to read entire graph representation | \(K=E\) edges |
| Finding one position | Input-dependent, worst-case \(N\) | 1 index or not-found status |

Output-sensitive analysis avoids hiding unavoidable costs when the output is very large.

## 23. How to prove reading and writing lower bounds

### 23.1. Proving a reading lower bound

1. Pick an unread input position or item.
2. Keep all observed parts unchanged.
3. Construct two valid inputs differing at the unread part.
4. Prove the correct answers of the two inputs differ.
5. Deduce that the algorithm must read that position to distinguish them.
6. Count the number of positions needing to be read in the worst case.

For structured problems or random inputs, adjust the argument according to the promise, distribution, and error probability.

### 23.2. Proving a writing lower bound

1. Identify the output contract: explicit list, byte stream, implicit structure, or view.
2. Count the number of items or bits mandatory to output.
3. Prove each item/bit must be written or transmitted at least once.
4. Deduce the minimum number of write operations.

If the output is compressed, use the encoded size or description size instead of the expanded size.

## 24. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming an input of \(N\) items always requires reading all of them | There may be a promise, index, or a question depending on only a part | Prove each item can affect the answer |
| Applying a reading bound for arbitrary inputs to sorted inputs | The promise changes the set of valid inputs | Clearly state the input class |
| Confusing comparison count with read count | An algorithm may read an item multiple times or read without comparing | Define the unit of work |
| Forgetting the writing bound when output is large | Ignores unavoidable cost of outputting results | Count explicit output size |
| Applying \(\Omega(K)\) to compressed output | Compressed representation can be much shorter | Use bit count of required representation |
| Adding reading and writing bounds into a time bound in all parallel models | Reads/writes may overlap on separate resources | Distinguish work from elapsed time |
| Omitting preprocessing cost when using an index | Query bound does not reflect total lifecycle | Report preprocessing and query separately |
| Treating decompressed data as bytes read from disk | The device only transfers the compressed representation | Separate I/O bound and decompression bound |
| Asserting every randomized algorithm still must read everything | Some guarantees allow error probability or sampling | State error level and distribution model |

## 25. Procedure for evaluating a read/write lower bound

When analyzing a problem:

1. **Determine input representation.** Count elements, records, words, or bits.
2. **Determine output representation.** Full list, byte stream, compressed description, or view.
3. **State valid input class.** Are there promises on order, value range, sparsity, or preprocessed data?
4. **Determine needed information.** Can the result change when one input item changes?
5. **Use an adversary.** Construct two indistinguishable inputs if the algorithm skips an item.
6. **Count read operations.** Distinguish random access, sequential scan, and block reads.
7. **Count mandatory output.** Compute number of items and bits that must be output.
8. **Choose cost model.** Bit, word-RAM, I/O, streaming, or parallel.
9. **Combine bounds.** Only add reads and writes when the total-work model allows; if measuring parallel elapsed time, examine overlap capability.
10. **Separate preprocessing.** If an index or cache exists, report construction and query costs.
11. **State output-sensitive complexity.** Keep parameter \(K\) if output varies with input.
12. **Compare with a specific algorithm.** If the algorithm matches the lower bound, remaining optimizations may lie in constant factors, memory, or I/O.

## 26. Self-check exercises

### Exercise 1

An algorithm computes the exact sum of \(N\) arbitrary numbers. Why must it read \(\Omega(N)\) numbers in the worst case?

**Answer:** If a position is skipped, the value at that position can be changed without altering the observation history while changing the sum. The algorithm cannot always answer correctly for both inputs.

### Exercise 2

An algorithm must explicitly output \(K\) integers, each occupying one word. What is the minimum writing bound in word-RAM?

**Answer:** \(\Omega(K)\) word writes.

### Exercise 3

A filter reads \(N\) elements and outputs \(K\) qualifying elements. What is the read/write lower bound if every element can affect the result and the output is explicit?

**Answer:** \(\Omega(N+K)\) read and write operations in a sequential total-work model.

### Exercise 4

Summing an array has output of only one number. Can we conclude the writing bound is \(\Omega(N)\)?

**Answer:** No. Output only needs one number; the reading bound is \(\Omega(N)\), while the writing bound can be \(O(1)\) machine words.

### Exercise 5

An input has \(L\) bits, and a machine word has \(W\) bits. If the entire input must be read, at least how many word reads are needed?

**Answer:** \(\Omega(\lceil L/W\rceil)\) word reads.

### Exercise 6

A query algorithm uses an existing index and reads only \(O(\log N)\) items. Does this contradict the \(\Omega(N)\) reading bound for searching in an unsorted array?

**Answer:** No. The \(\Omega(N)\) bound applies to an unsorted array without an auxiliary index. With an index, preprocessing and index storage costs belong to a different model and need to be counted separately if evaluating the entire lifecycle.

### Exercise 7

The output is the set \(\{1,2,\ldots,N\}\). If the API allows returning the interval description \([1,N]\), is writing \(N\) numbers mandatory?

**Answer:** No. Only an interval description of size \(O(\log N)\) bits needs to be written. If the caller requests expanding the list, the expansion step still requires \(\Omega(N)\) output items.

## 27. Conclusion

Input-reading lower bounds arise from the fact that an algorithm must observe enough information to distinguish inputs with different answers. Output-writing lower bounds arise from the output representation size required by the contract. If every input item can affect the answer and the result must explicitly output \(K\) items, total read/write work has an \(\Omega(N+K)\) lower bound in an appropriate sequential model.

These bounds depend on the input class, representation, cost unit, and output interface. Promises, indices, preprocessing, compressed data, implicit output, and I/O overlap capability can change the bound to use. When proving, clearly identify which information must be read, which content must be written, and which model is counting; then use an adversary argument for the reading bound and representation size for the writing bound.
