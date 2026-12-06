# Loop body cost is not always constant

When seeing a loop running \(n\) times, we often conclude the time is \(O(n)\). This conclusion is true only when the cost of each loop body execution is bounded by a constant. In real programs, a single statement inside a loop might search a list, copy a string, shift array elements, allocate memory, or call a function whose cost depends on the data. Then, the cost of each individual iteration must be computed and summed.

The core principle is:

\[
T(n)=T_{\mathrm{init}}(n)+\sum_{i=1}^{k(n)} C_i(n)+T_{\mathrm{end}}(n)
\]

where \(k(n)\) is the number of iterations and \(C_i(n)\) is the actual cost of the loop body on the \(i\)-th iteration. If every \(C_i(n)=O(1)\), the total cost of the loop body is \(O(k(n))\). If the per-iteration cost varies, keep the sum and simplify after evaluating.

This lesson belongs to the **Loops** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, we focus on determining the cost inside a loop, summing over iterations, and distinguishing worst-case, expected, and amortized costs when operations have varying cost.

## Learning objectives

After this lesson, you can:

- Explain why the iteration count alone does not determine the complexity of an entire loop.
- Determine the cost of statements, function calls, and data structure operations inside a loop body.
- Write the total cost across iterations and use summations to find asymptotic bounds.
- Analyze nested loops when the inner body cost depends on the indices.
- Recognize the impact of searching, copying, inserting, deleting, allocating, and I/O.
- Distinguish worst-case, expected, and amortized costs when operations have variable cost.

## 1. Iteration count and per-iteration cost are two separate factors

Consider a loop with \(n\) iterations:

~~~text
for i = 1 to n:
    do_work(i)
~~~

If do_work always takes a number of operations bounded by a constant, we have:

\[
T(n)=\sum_{i=1}^{n}O(1)=O(n)
\]

However, if the cost at iteration \(i\) is \(C_i\), the right expression must be:

\[
T(n)=\sum_{i=1}^{n}C_i
\]

For example, if the \(i\)-th iteration processes a data segment of length \(i\), then \(C_i=\Theta(i)\). Then:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)=\Theta(n^2)
\]

The loop still runs exactly \(n\) times, yet total time is quadratic because the cost per iteration grows progressively.

### Cost model of a loop body

When analyzing, a loop body can be split into components:

- Condition checking and control variable updates.
- Primitive operations with constant cost.
- Function calls, which must be analyzed by the complexity of those functions.
- Data structure operations, depending on the structure's size and state.
- Data copying or conversion, depending on the amount of data processed.
- I/O operations, which may depend on the number of bytes or blocks transferred.

Do not judge a function call by its line count. Examine how many operations the function performs and which parameters those operations depend on.

## 2. How to construct the total cost sum

A useful workflow is:

1. Determine the iteration count \(k(n)\).
2. For an arbitrary iteration \(i\), determine the data state at that point.
3. Compute or bound the cost \(C_i(n)\) of the loop body.
4. Write the sum \(\sum_{i=1}^{k(n)}C_i(n)\).
5. Add initialization, condition, update, and finalization costs if they are not dominated by the loop body cost.
6. Simplify the sum using known formulas or upper and lower bounds.

If \(C_i\) varies with the input data rather than only with \(i\), specify whether best-case, worst-case, or expected analysis is intended. One can write \(C_i(x)\) to emphasize that cost depends on input \(x\).

### Example: cost increasing linearly with iteration

~~~text
for i = 1 to n:
    scan_first_i_items(A)
~~~

Suppose scan_first_i_items traverses exactly \(i\) elements, each taking constant time. The cost of iteration \(i\) is \(\Theta(i)\). Total:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)
=\Theta\left(\frac{n(n+1)}2\right)
=\Theta(n^2)
\]

### Example: cost decreasing with iteration

~~~text
remaining = n
while remaining > 0:
    process_one_batch(remaining)
    remaining = floor(remaining / 2)
~~~

If process_one_batch processes all remaining elements, the cost per iteration is respectively:

\[
n,\frac n2,\frac n4,\ldots
\]

The total cost is bounded by a geometric sum:

\[
n+\frac n2+\frac n4+\cdots < 2n
\]

Because the first iteration already costs \(\Theta(n)\), the total is \(\Theta(n)\), even though the iteration count is only \(\Theta(\log n)\). This is a case where both iteration count and per-iteration cost must be computed.

## 3. Function calls inside a loop

A function call can have varying cost depending on its parameters. If the loop calls function \(F\) on an input of size \(m_i\) at iteration \(i\), and the function has cost \(T_F(m_i)\), then:

\[
T(n)=\sum_{i=1}^{k(n)}T_F(m_i)
\]

If every call processes data of size \(n\), the sum can be \(k(n)T_F(n)\). If argument sizes vary, one must sum over the exact sequence \(m_i\).

### Calling a linear search function

~~~text
for i = 1 to n:
    position = linear_search(A, key[i])
~~~

If \(A\) has \(n\) elements and each search has worst-case cost \(\Theta(n)\), then \(n\) calls have total cost:

\[
T(n)=n\cdot\Theta(n)=\Theta(n^2)
\]

There are very few lines in the loop body, yet the function call makes each iteration's cost linear.

If the data is indexed or uses a hash table, the cost per query can differ. In that case, include the cost of building and updating the data structure rather than looking only at the queries.

### Calling a function with shrinking/growing size

~~~text
for i = 1 to n:
    process_prefix(A, i)
~~~

If process_prefix scans \(i\) elements, total cost is:

\[
T(n)=1+2+\cdots+n=\Theta(n^2)
\]

If the function only reads one element by index, cost per iteration is \(O(1)\), and total will be \(O(n)\). Function name or call line count is not enough to conclude; the function's contract and cost must be known.

## 4. Array operations can cost more than constant time

Some operations on arrays have cost depending on position and current element count.

### Indexed access

In the RAM model, accessing A[i] on a fixed-size array is typically viewed as \(O(1)\). Therefore:

~~~text
for i = 0 to n - 1:
    x = A[i]
~~~

has time \(\Theta(n)\), if each iteration accesses one element and performs constant work.

### Inserting at the front of an array

For a contiguously stored array, inserting an element at the front usually requires shifting existing elements to the right. If before the \(i\)-th insertion there are already \(i-1\) elements, the shifting cost is \(\Theta(i)\).

~~~text
for i = 1 to n:
    insert_at_front(A, value[i])
~~~

Total elements shifted:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}2
\]

Therefore total time is \(\Theta(n^2)\).

### Appending to the end of a dynamic array

Appending an element to the end of a dynamic array typically costs \(O(1)\) if capacity remains. When the array is full, the system may allocate a larger region and copy old elements, making that single append cost \(O(n)\).

If capacity grows by a fixed factor, such as doubling, the total number of elements copied across \(n\) appends is a geometric series bounded by \(O(n)\). Thus, the total cost of \(n\) appends is \(O(n)\), and the amortized cost per append is \(O(1)\).

This is the difference between:

- Worst-case bound of an individual append: can be \(O(n)\).
- Amortized bound over a sequence of operations: \(O(1)\) per append.

When this operation sits inside a loop, choose the guarantee type matching the question. Do not assume every append is guaranteed to cost \(O(1)\) in the individual worst case, yet do not add \(O(n)\) for every append if analyzing an amortized capacity-growth policy.

## 5. String copying and text processing

In many languages, strings are immutable. String concatenation can create a new string and copy the old content.

### Appending characters one by one to an immutable string

~~~text
s = ""
for ch in characters:
    s = s + ch
~~~

Suppose there are \(n\) characters and each concatenation copies the entire current string. At iteration \(i\), the cost is \(\Theta(i)\). Total:

\[
T(n)=\sum_{i=1}^{n}\Theta(i)=\Theta(n^2)
\]

Even though the loop runs \(n\) times and each iteration has only one concatenation expression, total cost is quadratic due to cumulative copying.

### Using a resizable string builder

~~~text
builder = new StringBuilder()
for ch in characters:
    builder.append(ch)
s = builder.toString()
~~~

A string builder usually uses a resizable buffer. Most character appends have constant cost; when the buffer is full, it allocates a larger region and copies data. With a fixed-factor growth policy, expansions have linear total cost. Hence, \(n\) appends have \(O(n)\) amortized cost, not even counting final result conversion which is also usually linear in string length.

Conclusions depend on language, library, and implementation. One must know whether string concatenation copies or has specific optimizations before applying this model.

## 6. Nested loops with varying inner body cost

With two nested loops, not only can the inner loop's iteration count vary with the outer loop; the cost of work inside the inner loop can also vary.

Consider:

~~~text
for i = 1 to n:
    for j = 1 to i:
        scan_first_j_items(A)
~~~

At each pair \((i,j)\), the function scans \(j\) elements and thus costs \(\Theta(j)\). Total cost is:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{i}\Theta(j)
\]

Evaluating the inner sum:

\[
T(n)=\Theta\left(
\sum_{i=1}^{n}\frac{i(i+1)}2
\right)
\]

Since \(\sum_{i=1}^{n}i^2=\Theta(n^3)\), we have:

\[
T(n)\in\Theta(n^3)
\]

If we only counted the number of pairs \((i,j)\), we would obtain \(\Theta(n^2)\), yet that result misses the cost of scanning \(j\) elements for each pair.

### General formula for nested loops

If the outer loop has \(n\) iterations, the inner loop at iteration \(i\) has \(m_i\) iterations, and the cost of each execution of the inner body is \(C_{i,j}\), then:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{m_i}C_{i,j}
\]

Only when all \(C_{i,j}=O(1)\) can we drop the cost inside the sum and count only index pairs.

## 7. Data-dependent cost at each iteration

Not all variable costs depend solely on the loop index. They may depend on data content, search outcomes, or structure state at that moment.

Example:

~~~text
for i = 1 to n:
    process(A[i])
~~~

Suppose the cost of processing element A[i] is \(c(A[i])\). Total cost is:

\[
T(A)=\sum_{i=1}^{n}c(A[i])
\]

If each element has length \(m_i\) and the processing operation is linear in length, we have:

\[
T(A)=\Theta\left(\sum_{i=1}^{n}m_i\right)
\]

If every element has length at most \(L\), an upper bound is \(O(nL)\). If the total length of all elements is \(M\), writing \(\Theta(M)\) can describe it more accurately.

### Worst case and average case

If the cost of process depends on data:

- Worst case uses the largest possible value of \(c(A[i])\) or the largest sum over all valid inputs.
- Average case requires a data distribution to compute the expectation of the sum.
- Linearity of expectation can be used:

\[
\mathbb E\left[\sum_{i=1}^{n}C_i\right]
=\sum_{i=1}^{n}\mathbb E[C_i]
\]

Linearity of expectation does not require the \(C_i\) to be independent. However, to replace every expectation with the same value, one needs the assumption that the distributions of corresponding iterations are identical.

## 8. Searching and deleting in lists

Consider a loop removing elements satisfying a condition one by one from an array-based list:

~~~text
i = 0
while i < length(A):
    if should_remove(A[i]):
        remove_at(A, i)
    else:
        i = i + 1
~~~

If remove_at must shift subsequent elements to fill the gap, one deletion can cost \(O(n)\). If the loop deletes \(O(n)\) elements, the worst-case bound can be \(O(n^2)\).

An alternative is creating a new list and appending only elements to keep:

~~~text
kept = []
for item in A:
    if not should_remove(item):
        kept.append(item)
~~~

If checking the condition costs \(O(1)\) and appending costs \(O(1)\) amortized, total time is \(O(n)\), along with \(O(n)\) memory for the new list.

Two code snippets can produce the exact same result yet have vastly different costs because deleting in the middle of an array must shift data. When analyzing a loop, also examine the effect of operations on the state and size of the data structure in later iterations.

## 9. I/O cost inside a loop

An iteration may read or write data outside main memory. If each iteration reads a data block of size \(B\), distinguish:

- Number of read calls.
- Total bytes or elements read.
- Number of I/O blocks actually transferred between storage tiers.

Example:

~~~text
for each record in file:
    read_record()
    process(record)
~~~

If the file has \(N\) records and each record is read once, total data read is proportional to file size. In the block I/O model, if there are \(n\) elements and each block holds \(B\) elements, a sequential scan needs \(\Theta(n/B)\) block transfers.

If the loop body performs random accesses to disk locations or sends sequential network requests, the cost per iteration can be vastly greater than RAM operations. In that case, model latency or data transfers rather than just counting loop iterations.

## 10. Distinguishing worst-case, expected, and amortized costs in a loop

An operation inside a loop body can have multiple kinds of guarantees.

### Per-iteration worst-case cost

If each iteration has worst-case bound \(O(g(i))\), then a total worst-case bound can be written:

\[
T(n)=O\left(\sum_{i=1}^{n}g(i)\right)
\]

This is a safe way when guarantees for all inputs are needed, yet can be quite loose if the worst cases of individual iterations cannot happen simultaneously.

### Expected cost

If an operation has randomized cost or data is drawn from a specific distribution, we can compute:

\[
\mathbb E[T(n)]
=\sum_{i=1}^{n}\mathbb E[C_i]
\]

The source of randomness and distribution must be explicitly stated. Do not turn an expected bound into a per-run guarantee.

### Amortized cost

For appending to a dynamic array, a single resize can cost \(O(n)\), yet the total cost of \(n\) appends is \(O(n)\) under a fixed-factor capacity-growth policy. When placing the append operation inside an \(n\)-iteration loop, we can conclude an \(O(n)\) amortized total cost.

Amortized cost is a worst-case guarantee over a sequence of operations, not a probabilistic expectation. State the operation sequence and initial state of the data structure clearly.

## 11. Comprehensive example: building a result list

Suppose we need to filter \(n\) records, each of fixed size, and create a list of records meeting a condition.

~~~text
result = []
for record in records:
    if valid(record):
        result.append(record)
~~~

Suppose:

- valid(record) costs \(O(1)\).
- There are \(n\) records.
- append to a dynamic array has \(O(1)\) amortized cost.

Checking cost is \(O(n)\). There are at most \(n\) appends, giving \(O(n)\) total amortized cost. Hence total time is \(O(n)\), and the result list uses at most \(O(n)\) memory.

If append is replaced by inserting at the front:

~~~text
result = []
for record in records:
    if valid(record):
        result.insert(0, record)
~~~

Each insertion can shift all existing elements. In the case where every record is valid, the total number of shifts is:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2)
\]

Changing only the insertion position raised total cost from linear to quadratic. This is why the specific operation called in the loop body must be analyzed.

## 12. Common errors

- **Counting iterations and immediately concluding:** valid only when per-iteration cost is bounded by a constant.
- **Ignoring function calls:** the called function must be analyzed in terms of argument size.
- **Assuming all array operations are \(O(1)\):** indexed access is usually constant, yet inserting or deleting at the front may need shifting \(O(n)\) elements.
- **Assuming string concatenation is always constant:** immutable strings may require copying the entire current content.
- **Ignoring changes in structure size:** operation cost in later iterations may depend on elements added or deleted in earlier iterations.
- **Mechanically summing per-iteration worst-case bounds:** the result may be valid yet loose if worst cases cannot occur together.
- **Confusing amortized cost with expected cost:** amortized is a guarantee over an operation sequence, whereas expectation requires a probability distribution.
- **Counting nested loop pairs while forgetting inner body cost:** total pairs is not total operations if the inner body has cost depending on \(i,j\).
- **Ignoring I/O:** a network or disk read is not equivalent to an assignment in the RAM model.
- **Not stating assumptions:** conclusions depend on language, library, data structure, and cost model.

## 13. Procedure for analyzing loop body cost

When encountering a loop, perform these steps:

1. Determine the exact iteration count in terms of input size.
2. List the statements and function calls inside the body.
3. Look up or derive the cost of each operation based on the data structure and argument sizes.
4. Determine whether per-iteration cost depends on the index, data, or current state.
5. Write the total cost sum over iterations; for nested loops, use nested sums.
6. Choose the appropriate worst-case, best-case, expected, or amortized scenario.
7. Evaluate or bound the sum using familiar summation formulas.
8. Add initialization, allocation, conversion, and I/O costs if within the problem scope.
9. Simplify to \(O\), \(\Omega\), or \(\Theta\), clearly stating the resource and assumptions.
10. If results are for implementation, measure empirically to check constants and real bottlenecks.

## Conclusion

Iteration count is only part of the cost. Total time also depends on the work performed in each iteration, and that work can vary with the index, input content, or data structure state. The right way to analyze is to write the sum \(\sum_i C_i\), or nested sums for multi-level loops, and only then simplify using summation formulas and asymptotic bounds.

Operations such as linear search, inserting or deleting in arrays, concatenating immutable strings, and I/O can make a loop body cost more than constant time. Conversely, suitable data structures, string builders, or amortized analysis can reduce the total cost of the entire sequence of operations. Always analyze the exact operations, state, and guarantee types before concluding a loop's complexity.
