# Output size and limits when enumerating many results

When analyzing an algorithm, we usually focus on input size. However, there are problems that require an algorithm to produce very many results: enumerating all subsets, all permutations, all qualifying paths, or all valid solutions. In such cases, the output size itself can dominate running time and memory.

If the problem statement requires writing each result explicitly, the algorithm must spend at least enough time to output those characters, bits, or records. Therefore, a problem with a short input can still force the algorithm to generate a very large output. To evaluate this limit accurately, we must distinguish the number of results, the representation length of each result, the total output size, and the cost of generating results.

## 1. Learning objectives

After this lesson, you can:

- Distinguish input size, number of results, and total output size.
- Explain why explicitly outputting \(L\) units of data requires at least \(\Omega(L)\) time in a sequential output model.
- Write complexity in terms of output size and identify output-polynomial-time algorithms.
- Analyze enumeration problems where the number of results grows exponentially or factorially.
- Distinguish decision, counting, finding one solution, and enumerating all solutions.
- Understand the concepts of delay, time before the first result, and termination time after the last result.
- Distinguish working memory from memory used to store the entire output.
- Choose streaming, compression, or implicit representation appropriate to problem requirements.
- Present limits imposed by output and assumptions about result encoding.

## 2. Three quantities to separate

Let:

- \(n\) be the input size under a stated measure, such as number of bits or number of elements.
- \(K\) be the number of valid results the algorithm must output.
- \(\ell_i\) be the representation length of the \(i\)-th result.
- \(L\) be the total output length, including result contents and necessary delimiters.

We can write:

\[
L=\sum_{i=1}^{K}\ell_i + D,
\]

where \(D\) is the total number of units used for delimiters, labels, record lengths, or other formatting structures.

The three quantities \(n\), \(K\), and \(L\) answer three different questions:

| Quantity | Meaning | What needs to be known |
|---|---|---|
| \(n\) | Input size | How much initial data must the algorithm read and process? |
| \(K\) | Number of results | How many solutions or records need to be output? |
| \(L\) | Total output representation size | How many bits, characters, bytes, or data units must be written? |

If every result has length bounded by a constant, \(L\) is usually proportional to \(K\). But if results have varying lengths, knowing \(K\) alone is not enough to estimate output cost.

For instance, one algorithm might produce 100 paths, each containing only 2 vertices; another algorithm also produces 100 paths, yet each path has millions of vertices. The number of results is equal, while the total output sizes differ drastically.

In this lesson, when referring to \(L\), we measure in the unit specified by the output model: bits, bytes, characters, machine words, or records. If data uses variable-length encoding, clarify whether characters or bytes are being counted.

## 3. Lower bound imposed by writing output

Suppose output must be written explicitly over a sequential channel and each step can write only a constant number of data units. If the output has length \(L\), the algorithm needs at least an amount of operations proportional to \(L\):

\[
\boxed{T(n,L)=\Omega(L)}
\]

This is a lower bound arising from the output requirement, independent of the specific solution-finding algorithm. Even if the algorithm computes the answer via a very fast formula, if the problem requires printing all \(L\) characters, it still must write that full amount of data.

If each transfer can write a block of \(B\) units and the model measures block transfers, the corresponding bound is \(\Omega(L/B)\) transfers, assuming each block can be written full. If the model counts individual output characters or bits, the natural bound is \(\Omega(L)\).

### 3.1. Example: printing a long string

If an algorithm already has a string of \(L\) characters and must write the entire string to output, writing character by character takes \(O(L)\) time and also takes at least \(\Omega(L)\) time in the sequential output model. Thus, the output cost is \(\Theta(L)\).

One cannot call a string-output operation \(O(1)\) just because the print function call appears once in source code. A single text-writing statement can perform work proportional to content length.

### 3.2. A lower bound does not mean total time

The bound \(\Omega(L)\) only says the output part cannot be faster than that level. The algorithm may also have to find solutions, check conditions, sort results, or eliminate duplicates.

A general way to express this is:

\[
T(n,L)=T_{\mathrm{compute}}(n,L)+T_{\mathrm{write}}(L),
\]

with \(T_{\mathrm{write}}(L)=\Omega(L)\) in the sequential output model. Depending on the algorithm, the computation part may be larger than the output part, or the output part may be the dominating cost.

When upper bounds exist for both parts, we can add them to obtain a total time upper bound. Do not merely add asymptotic orders when the parts have complex dependencies on each other; use a sufficiently clear expression before simplifying.

## 4. Examples of large output sizes

### 4.1. Enumerating all subsets

Given a set \(S\) of \(n\) elements. The number of subsets of \(S\) is:

\[
K=2^n.
\]

If each subset is represented by a bit string of length \(n\), where the \(i\)-th bit indicates whether the \(i\)-th element belongs to the subset, then each result needs \(n\) bits. Total output size is:

\[
L=n2^n
\]

bits, excluding delimiters or labels.

Therefore, any algorithm that must explicitly print all subsets under this encoding needs at least:

\[
\Omega(n2^n)
\]

bit-output operations. Even if the next subset can be determined in a constant number of operations, writing its bit string still takes time proportional to \(n\).

A loop iterating over bitmasks can take the form:

~~~text
ENUMERATE-SUBSETS(n):
    for mask = 0 to 2^n - 1:
        for i = 0 to n - 1:
            output bit i of mask
        output separator
~~~

The outer loop has \(2^n\) iterations, and the inner loop writes \(n\) bits. Output time is \(\Theta(n2^n)\) under this model.

### 4.2. Enumerating all permutations

For \(n\) distinct elements, the number of permutations is:

\[
K=n!.
\]

Each permutation contains \(n\) elements. If each element is represented by a constant-length code, the output has size \(\Theta(n\cdot n!)\) units, excluding delimiters. If each element needs \(\Theta(\log n)\) bits to represent an index, total bit size is:

\[
L=\Theta(n!\,n\log n).
\]

Thus, enumerating all permutations has a time lower bound imposed by output corresponding to \(L\). An algorithm running in polynomial time in \(n\) cannot explicitly output all permutations when \(n\) grows without bound, because the output itself already has factorial size.

### 4.3. Enumerating paths in a graph

A graph can have a very large number of simple (vertex-non-repeating) paths. For certain graph families, the number of paths can grow exponentially in the number of vertices.

When enumerating paths, the length of each result depends on the number of vertices on the path. If \(P_i\) is the \(i\)-th path, the total number of vertices to write is:

\[
L_{\mathrm{vertices}}=\sum_{i=1}^{K}|P_i|.
\]

If edge labels, delimiters, or weights must also be written, those parts must also be counted in output size. Reporting only \(O(K)\) can underestimate cost when paths are long.

### 4.4. Printing numbers from 1 to \(N\)

Suppose the input is only the integer \(N\), binary encoded. The input length is:

\[
m=\Theta(\log N).
\]

If the problem requires printing all numbers from \(1\) to \(N\), each in binary, the total number of bits written has order:

\[
L=\Theta(N\log N).
\]

Because \(N\) can be approximately \(2^m\), output size can be exponential in input encoding length \(m\). An algorithm with time linear in \(N\) can still be exponential time in \(m\).

If \(N\) is encoded as a string of \(N\) unit symbols (unary encoding), input size is already \(\Theta(N)\). The same task can then take polynomial time in input size. This example shows that input encoding also affects what "polynomial" means.

## 5. Output scale can be much larger than input

An algorithm can take an input of size \(n\) yet produce \(2^n\), \(n!\), or even more results according to another rapidly growing function. This is not necessarily a flaw of the algorithm. The problem specification itself may require enumerating all results.

Two statements should be distinguished:

- "The algorithm is inefficient" may be a statement about how it searches for or generates results.
- "The output is too large to be output in polynomial time in \(n\)" may be an unavoidable limit due to the explicit enumeration requirement.

If every result must be written out, no algorithm can avoid the lower bound imposed by output length. Optimization can reduce non-output work, reduce constants, reduce duplicate data, or change representation if the problem permits; it cannot eliminate the amount of information the output specification mandates delivering.

## 6. Output-sensitive complexity

When output varies with the input, writing time solely in terms of \(n\) can obscure the essence. We can express time by:

\[
T(n,L),
\]

where \(n\) is input size and \(L\) is output size. This analysis is called **output-sensitive complexity**.

An algorithm with time:

\[
T(n,L)=O(p(n)+L)
\]

where \(p(n)\) is a polynomial in \(n\), has a computation cost polynomial in the input and an output part linear in the output. This is a desirable form of efficiency in enumeration problems.

If every result has constant length, we can replace \(L\) with \(K\) in the expression. If result lengths are not fixed, keep \(L\) or describe both \(K\) and record lengths.

### 6.1. Output-polynomial time

An algorithm has output-polynomial time if total running time is bounded by a polynomial in input size and output size, for example:

\[
T(n,L)=O((n+L)^c)
\]

for a constant \(c\) independent of the input.

This does not mean the algorithm runs in polynomial time in \(n\) alone. If \(L\) grows exponentially in \(n\), total time can still grow exponentially in \(n\), yet it is only polynomially larger than the size of data that must be output.

This evaluation criterion fits enumeration problems, because an algorithm cannot be considered inefficient merely because it needs time proportional to the volume of results the problem requires writing.

### 6.2. Example: finding all intersections

In computational geometry, an algorithm may take \(n\) line segments and have to list all their intersection points. Let \(K\) be the number of intersections. An output-sensitive algorithm can have time depending on both \(n\) and \(K\), rather than \(n\) alone.

If there are no intersections, \(K=0\), a good algorithm can finish much faster than when there are very many intersections. If there are \(K\) intersections, outputting them still requires at least \(\Omega(K)\) records or \(\Omega(L)\) data units, depending on representation.

This is why an expression like \(O(n\log n+K)\) can express performance better than \(O(n^2)\) when the algorithm truly performs work proportional only to the intersections found.

## 7. Distinguishing decision, counting, search, and enumeration

Problems on the same mathematical objects with different output requirements can have very different complexities.

| Problem type | Required output | Costs to analyze |
|---|---|---|
| Decision | Whether a solution exists (Yes/No) | Cost to gather enough information to answer correctly |
| Search (find one) | One valid solution if one exists | Cost to find and output one solution |
| Counting | Number of solutions | Cost to compute the count and represent the count |
| Enumeration | All solutions | Cost to find, maintain state, and output every solution |

For example, for the problem of subsets summing to a target value:

- The decision problem asks whether any subset satisfies the condition.
- The search problem asks to produce one qualifying subset.
- The counting problem asks to return the number of qualifying subsets.
- The enumeration problem asks to output every qualifying subset.

If there are \(K\) solutions, the output of the enumeration problem can be large in terms of \(K\) and the total length of solutions. The counting problem only needs to write a single integer, which may take \(\Theta(\log(K+1))\) bits to represent the count, even though computing the count can still be hard.

One cannot infer that a counting problem is easy just because the output is short; computing the count can require huge work. Conversely, an enumeration problem can require time at least proportional to the output even when finding the next solution is very easy.

## 8. Delay in enumeration algorithms

For enumeration problems, total time is not the only metric. Users may want to know whether the algorithm produces the first result quickly, whether it pauses long between two results, and whether it finishes quickly after the last result.

**Delay** is the time between two consecutive outputs, usually also including:

- Time from start to the first result.
- Time between two consecutive results.
- Time from the last result until the algorithm confirms no more results remain.

An algorithm has **polynomial delay** if every time interval mentioned above is bounded by a polynomial in input size \(n\), independent of the result's index.

### 8.1. Why is delay useful?

Suppose a problem has billions of results. A user might not need to wait for the entire list to finish; they want to receive the first result and keep receiving results steadily.

Two algorithms with the same total time can give different experiences:

- Algorithm A takes a very long time to find the first result and then outputs the rest rapidly.
- Algorithm B finds the first result quickly and continues outputting each result with a bounded time gap.

For interactive systems, B can be more useful even if total times of the two algorithms are similar.

### 8.2. Delay and output-polynomial

Polynomial delay is a strong guarantee on per-result output progress. If every result has a non-empty representation and output is counted in delay, a polynomial-delay algorithm usually has total time polynomial in \(n\) and result count \(K\). Since \(K\) does not exceed output size \(L\) in delimited record units, total time can also be polynomially bounded in \(n+L\).

The converse does not always hold. An algorithm with total time polynomial in \(n+L\) could still spend a very long interval before outputting the first result and only then write most of the output. Good total time in output size does not automatically guarantee small delay in input size.

When reading research results on enumeration algorithms, check whether the authors prove total time, average time between results, or maximum delay.

## 9. Memory when enumerating many results

Large output raises another question: does the algorithm need to hold all results in memory before returning?

### 9.1. Storing all results

If a program builds a list containing all \(K\) results, memory allocated for output can require \(\Theta(L)\) units. If \(L\) grows exponentially, storing all output can exceed available memory even when the algorithm can generate each result quickly.

An API returning a data array containing all results usually must hold the output structure until data generation completes or is handed off to the next layer. When evaluating memory, this data portion must be counted if it exists concurrently.

### 9.2. Streaming output

If the interface allows writing each result as soon as it is found, the algorithm can use streaming output:

1. Find the next result.
2. Write that result to output.
3. Free or reuse the buffer of the just-written result.
4. Continue finding the next result.

This can reduce retained output memory from \(O(L)\) down to \(O(\ell_{\max})\), where \(\ell_{\max}\) is the size of the largest record being generated, plus algorithm state memory and I/O buffers.

Streaming does not by itself reduce total bits to output or total output time. It primarily reduces the need to hold the entire list and lets the user receive results early.

### 9.3. Working memory and output memory

When reporting space, separate:

- **Working memory:** data and algorithm state needed to continue computation.
- **Output buffer memory:** temporary area to format or batch data before writing.
- **Result storage memory:** area holding generated results not yet transmitted.
- **Input memory:** initial data.

An algorithm may use \(O(n)\) working memory and stream results, while another version uses \(O(L)\) memory to store everything. Do not merge these parts if the goal is to evaluate the ability to handle large outputs.

## 10. Compression and implicit result representation

The \(\Omega(L)\) lower bound applies when an explicit output of length \(L\) is required in the chosen output model. If the problem permits a compressed representation or implicit description, the size of data to output can be much smaller.

For example, the set of all binary strings of length \(n\) has \(2^n\) elements. If required to write each string, output has at least \(n2^n\) bits, excluding delimiters. Yet if permitted to return the description "all binary strings of length \(n\)", that description has size proportional only to \(\log n\) or the parameter size to encode, depending on format.

These two results do not fulfill the same output contract:

- An explicit list allows the recipient to access each string immediately without generating it themselves.
- An implicit description requires the recipient to understand the rule and possibly generate elements themselves when needed.

When using compression, disclose:

- Compression format and representation size.
- Time to generate the representation.
- Time to decompress or generate one result.
- Memory needed for decompression.
- Whether the recipient accepts an implicit representation or requires an explicit list.

One must not use the compressed description size to report the cost of a task requiring outputting each result if the recipient still has to decompress the entire list.

## 11. Result ordering, duplicates, and formatting

Output requirements can significantly alter costs beyond writing content.

### 11.1. Is ordering required?

If results can be output in any order, the algorithm can produce them in the natural order of the search process. If the problem requires sorting results by a key, the algorithm may have to store or sort them.

If there are \(K\) results and each result is treated as a record with a comparable key, sorting can require \(O(K\log K)\) comparisons in the comparison model, in addition to output cost \(L\). If keys or records have variable length, comparison cost can also depend on data length.

### 11.2. Can there be duplicate results?

A search process can generate the same solution via multiple branches. If output requires each solution to appear only once, the algorithm must avoid or eliminate duplicates.

A visited set, hash table, or sorting structure can help deduplicate, yet they require time and memory. If output allows duplicates, algorithm cost and correctness are defined differently.

### 11.3. Formatting is also output

If each record requires labels, brackets, commas, newlines, or Unicode encoding, those components all contribute to \(L\). Converting an integer to a decimal string has cost depending on digit count. Encoding Unicode characters into UTF-8 can require a different number of bytes than characters.

Therefore, when estimating output size, do not count only logical values. Account for the actual formatting the system must write or transmit.

## 12. Procedure for analyzing an enumeration problem

The following sequence can be used when evaluating an algorithm that must produce many results:

1. **Identify the output contract.** Need one result, result count, or all results? Are ordering and deduplication required?
2. **Identify the encoding.** Is each result represented by bits, bytes, characters, indices, lists, or a compressed structure?
3. **Compute the number of results \(K\).** Find a suitable formula or upper bound in terms of the input.
4. **Compute each result's length.** If length varies, determine total \(L=\sum_i\ell_i+D\).
5. **Apply the output lower bound.** With explicit output and sequential output, total time is at least \(\Omega(L)\).
6. **Analyze the search part.** Count the cost of finding solutions, checking, deduplicating, and maintaining state.
7. **Analyze delay.** Determine time before first result, between results, and after last result.
8. **Analyze memory.** Separate working memory, buffers, input, and result storage area.
9. **Check streaming or compression feasibility.** Use only when the output contract permits.
10. **Report in terms of input and output.** Use \(T(n,L)\), \(T(n,K)\), or an equivalent expression suited to record lengths.

## 13. Synthesis example: enumerating qualifying solutions

Suppose a problem has input size \(n\) and \(K\) solutions. Each solution \(i\) has length \(\ell_i\), with total length \(L\). An enumeration algorithm may consist of:

- Preprocessing input with cost \(P(n)\).
- Finding or updating state to generate the next solution.
- Formatting and writing the solution.
- Terminating when no solutions remain.

If the algorithm has maximum delay \(d(n)\) per result, including time before the first result and after the last result, one form of total time bound is:

\[
T(n,K,L)=O(P(n)+(K+1)d(n)+L),
\]

if writing \(L\) output units is not yet fully counted in \(d(n)\). If delay already includes all formatting and output of each result, do not add \(L\) a second time.

This expression shows three cost sources: preprocessing, time intervals to find each result, and total data volume that must be written. Delay must be defined very clearly to avoid double counting or omitting the output part.

If \(K=0\), the algorithm may still need preprocessing time and time to confirm there are no solutions. If \(K\) is large, total time grows with result count and representation size. If solutions have differing lengths, \(L\) is a more accurate parameter than \(K\).

## 14. Common mistakes

- **Analyzing solely by input size.** For enumeration problems, total output can be exponentially or factorially larger than input.
- **Equating result count with output size.** A result can be one bit or a path of thousands of vertices.
- **Ignoring the output lower bound.** If \(L\) data units must be explicitly written, an algorithm cannot finish the output part in \(o(L)\) time in the sequential model.
- **Calling every output-polynomial algorithm polynomial-time in the input.** Output can be exponentially large in input size.
- **Using \(K\) instead of \(L\) when record length varies.** One must compute actual total length or a sufficiently tight bound.
- **Confusing total time with delay.** Good total time does not guarantee the first result appears early or gaps between results are short.
- **Claiming streaming reduces total output volume.** Streaming reduces result-storage memory and can improve time to first result; it does not remove the \(\Omega(L)\) lower bound.
- **Failing to count delimiters and encoding.** Actual formatted data can be larger than the number of logical values.
- **Failing to count sorting or deduplication costs.** Ordering and uniqueness requirements can add time and memory.
- **Using a compressed description for a task requiring an explicit list.** One must respect the output contract and include decompression cost if the recipient needs every element.
- **Confusing counting problems with enumeration.** Returning the number of solutions usually has a much shorter output than outputting each solution, though the cost of computing the count still requires separate analysis.

## 15. Self-check exercises

### Exercise 1: Enumerating subsets

A set has \(n\) elements. An algorithm must output every subset as a bit string of length \(n\). Compute the number of results and output size.

**Solution.** There are \(K=2^n\) subsets. Each subset needs \(n\) bits, so total output is \(L=n2^n\) bits, excluding delimiters. Therefore, explicit output time has lower bound \(\Omega(n2^n)\).

### Exercise 2: Result count is insufficient to estimate output

Two algorithms both output \(K\) paths. Algorithm A has paths of average length 3 vertices; algorithm B has paths of average length \(n/2\) vertices. What quantity must be used to compare output cost?

**Solution.** Total path length \(L=\sum_i |P_i|\), along with formatting, must be used. Under the stated average assumptions, A has total output vertices around \(3K\), while B has around \(Kn/2\). Knowing \(K\) alone is insufficient.

### Exercise 3: Binary input

The input is an integer \(N\) encoded in binary, and the algorithm must print all numbers from 1 to \(N\). Why can time linear in \(N\) be exponential time in input size?

**Solution.** Input encoding length is \(m=\Theta(\log N)\), so \(N\) can grow like \(2^m\). Printing \(N\) numbers alone requires at least \(\Omega(N)\) records and usually \(\Theta(N\log N)\) characters or bits depending on representation. Thus, time linear in the value \(N\) is exponential in \(m\).

### Exercise 4: Delay and total time

An algorithm completes the entire list in polynomial time in \(n+L\), yet only outputs the first result after \(2^n\) time. Can we conclude the algorithm has polynomial delay?

**Solution.** No. Polynomial delay requires that time before the first result, between results, and after the last result all be bounded by a polynomial in input size \(n\). A \(2^n\) wait before the first result violates this condition, even though total time may be polynomial in output size \(L\).

### Exercise 5: Streaming and memory

An algorithm can find each solution and immediately write it to a file. Why can its memory be smaller than a version storing all results?

**Solution.** The full-storage version must hold roughly \(L\) output data units simultaneously. The streaming version needs only search state, write buffer, and memory for the record currently being generated, which can be \(O(S+\ell_{\max})\) where \(S\) is working memory and \(\ell_{\max}\) is maximum record size. Total time and total written data volume still must be fully accounted for.

## 16. Conclusion

For problems requiring enumerating many results, output size is an essential part of complexity analysis. Result count \(K\) and total representation length \(L\) are two different quantities; if results have variable length, track both or use \(L\) directly.

When \(L\) data units must be explicitly output, the output part has lower bound \(\Omega(L)\). Therefore, time should be described in terms of both input size and output size, while also examining delay, working memory, formatting, ordering, duplicates, and streaming capability. If a compressed or implicit representation is used, state clearly how the output contract has changed. A good analysis shows which part of the cost is created by the algorithm and which part is an unavoidable limit of the volume of results required by the problem.
