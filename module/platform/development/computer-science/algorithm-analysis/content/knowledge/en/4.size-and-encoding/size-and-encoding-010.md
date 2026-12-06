# Distinguishing fixed parameters, varying parameters, and domain data

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we learn how to analyze the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O costs, and experimental measurement to evaluate solutions by input scale.

This lesson belongs to the **Input Size and Encoding** chapter. When analyzing an algorithm, one must determine which quantities actually grow with problem size, which quantities are held fixed within the scope under consideration, and which domain data can change the execution path. Confusing these three groups makes it easy to write the wrong time function, overlook data-processing costs, or draw asymptotic conclusions unsuited to how the system is used.

We will use three questions to classify:

- **Fixed parameters:** which quantities remain unchanged as problem size grows in the model under consideration?
- **Varying parameters:** which quantities describe scale, structure, or workload and can grow across inputs?
- **Domain data:** which actual values are processed by the algorithm, and do their characteristics affect operation counts or representation sizes?

These three groups play different roles. A domain value can give rise to a varying parameter when we measure one of its properties, such as customer ID length or the number of distinct customers.

## 1. Why must we distinguish types of quantities?

A statement like "the algorithm runs in linear time" is usually understood as time growing linearly with input size. Yet the input can have multiple dimensions: number of records, number of fields per record, number of queries, key length, vertex and edge counts, or number of bits of an integer.

If we denote everything simply by n, we can lose critical information.

For example, a program iterates through n records, and for each record iterates through k tags attached to it. The number of operations is proportional to:

\[
T(n,k)=\Theta(nk)
\]

If k always equals 4 across all inputs of the system, we can treat k as constant and write the time as \(\Theta(n)\). But if k grows alongside n, such as \(k=n\), the time becomes \(\Theta(n^2)\).

The same code structure can yield different asymptotic conclusions depending on how we define the input family. Therefore, before simplifying an expression, state clearly which parameters are fixed and which parameters are allowed to vary.

### 1.1. A time function can have multiple parameters

Instead of always writing \(T(n)\), we may need to write:

- \(T(n,m)\): two independent input sizes.
- \(T(V,E)\): number of vertices and edges of a graph.
- \(T(n,q)\): data size and number of queries.
- \(T(n,L)\): number of records and maximum key length.
- \(T(n,b)\): number of elements and number of bits of a numeric field.

This is a multi-parameter model. It helps preserve factors that affect cost, rather than collapsing them into an ambiguous single variable.

If there is a relationship between parameters, we can substitute after stating that relationship. For example, if \(m=\Theta(n)\), the expression \(T(n,m)=\Theta(nm)\) becomes \(\Theta(n^2)\). If m is always bounded by a constant independent of n, the same expression can simplify to \(\Theta(n)\).

### 1.2. The three groups of quantities are not always mutually exclusive

Fixed parameters and varying parameters describe how a quantity varies across an input family. Domain data describes the content that the application processes.

For example, an order has a customer ID field:

- The specific customer ID value is domain data.
- Customer ID length can be a varying parameter if IDs vary in length.
- If the system allows IDs of at most 12 characters and the model treats that limit as fixed, the bounded length can be treated as a constant when analyzing in terms of order count.
- If the ID is an arbitrary string with no fixed limit, length must be kept in the model when processing cost depends on it.

Therefore, one should not classify solely by looking at variable names or data types. Examine how the quantity varies within the scope of the problem and how the algorithm uses it.

## 2. Fixed parameters

A fixed parameter is a quantity kept constant while studying growth along one or more primary dimensions.

Examples:

- Number of state types in a protocol with a fixed specification.
- Number of dimensions of a space if the application always works with three-dimensional data.
- Alphabet size if the algorithm only processes a fixed character set.
- Fixed number of fields in each record of a format.
- A fixed configuration threshold of the algorithm.
- Number of processors P when analyzing a specific parallel configuration.

If k is a constant independent of n, then:

\[
\Theta(nk)=\Theta(n)
\]

Because k does not grow with n, it only affects the constant factor in the single-variable model.

### 2.1. Fixed in a model does not mean invariant across all systems

A parameter is considered fixed only relative to the question being analyzed.

For example, an image processing algorithm has three color channels. If always analyzing RGB images, the number of channels is 3 and can be treated as constant. Yet a multispectral imaging system has a channel count varying by device; when comparing images with different channel counts, channel count must be kept as a parameter.

Similarly, the number of query types may be fixed in a small application, yet become a varying parameter when designing a platform allowing arbitrary new query types.

State the scope clearly:

- "With fixed dimension d equal to 3" is a specific assumption.
- "With arbitrary dimension d" is a different model.
- "With at most 20 fields" only says fields are bounded; one must determine whether the limit is genuinely independent of n and treated as constant in the model.

### 2.2. Bounded parameters and fixed parameters

A quantity may vary while always staying within a fixed interval. For example, each record has from 1 to 8 tags. The tag count k is not the same value in every record, yet \(k\leq 8\).

If the algorithm processes each tag in constant cost, the total number of tags across n records is at most \(8n\), hence bounded by \(O(n)\). In asymptotic analysis in n, the bound 8 is a constant.

However, if that limit is configurable and can increase with deployment scale, we should keep it as a parameter. For instance, if a system expands the maximum tag count with the number of customer segments, k may no longer be constant across the family of systems being compared.

Points to distinguish are "constant within a single run", "bounded by a constant", and "constant across the entire input family being analyzed". These three statements are not equivalent.

## 3. Varying parameters

A varying parameter is a quantity that can take different values when inputs or workloads change. It usually describes the scale or structure of the problem.

Common examples:

| Symbol | Common meaning |
|---|---|
| n | Number of elements, records, or nodes |
| m | Number of elements in second dimension, edges, or relations depending on problem |
| V | Number of vertices in a graph |
| E | Number of edges in a graph |
| q | Number of queries |
| u | Number of updates |
| L | Maximum length of a key or string |
| B | Total bytes of input data |
| b | Number of bits needed to represent one value |
| k | Output size or number of elements returned |

No symbol carries a fixed meaning for every problem. What matters is defining each parameter as soon as it is used.

### 3.1. Keep dimensions independent when relationships are unknown

Suppose an algorithm compares every pair of elements from two lists of sizes n and m. The running time is:

\[
T(n,m)=\Theta(nm)
\]

If the two lists always have the same size, \(m=n\), we have \(\Theta(n^2)\). Yet if the second list always has 10 elements, time in n is \(\Theta(n)\). If m is much larger than n, writing only \(T(n)\) can hide the dominating factor.

For graphs, an algorithm traversing adjacency lists usually takes \(O(V+E)\) time. If the graph is sparse, E can be nearly linear in V; if the graph is dense, E can grow as \(V^2\). We should not replace \(V+E\) with a single-variable function without stating an assumption on graph density.

### 3.2. Data parameters and workload parameters

Some parameters describe stored data:

- n: number of records.
- d: number of distinct values.
- L: key length.
- B: total byte capacity.
- s: average size of one record.

Some parameters describe how data is used:

- q: number of queries.
- u: number of updates.
- r: number of concurrent threads.
- k: number of results returned per query.
- p: proportion of queries of a given type.

These two groups can interact. For example, data processing time may depend on n, while total serving time depends on both n and q:

\[
T(n,q)=P(n)+qQ(n)
\]

If each query returns k records on average, result-output cost may add a component depending on k:

\[
Q(n,k)=Q_{\text{lookup}}(n)+\Theta(k)
\]

The model must reflect the quantities that actually change the amount of work.

## 4. What is domain data?

Domain data consists of values carrying meaning in the application domain, such as:

- Order ID, customer ID, product ID.
- Amount, quantity, discount rate.
- Creation date, payment timestamp, delivery deadline.
- Order status, transaction type, region.
- Description text, address, search string.

These values are the actual content the program processes. They do not automatically become input size in the same way.

For example, when iterating through n orders and summing the quantity field, the order count n may be the primary scale parameter. The quantity values are domain data. If each addition on a fixed numeric type is treated as a constant operation, total time is \(\Theta(n)\), independent directly of the sum of quantity values.

Yet if quantity is stored as an arbitrary-length integer, addition cost depends on bit count. In that case, the representation length of the domain value can become a varying parameter.

### 4.1. Domain values can affect the execution path

Even when values do not change input size, they can still affect actual operation counts.

Examples:

- Linear search can stop early if the key lies at the start of the list.
- A branching algorithm may take a different branch depending on data values.
- A hash table may experience different collision counts depending on key distribution.
- A compression algorithm can produce short or long output depending on data repetition level.
- A filter may return very few or very many records depending on business conditions.
- Sorted data can allow some algorithms to terminate early.

Therefore, we often describe data characteristics using additional parameters such as distribution, number of distinct values, duplicate rate, distribution skew, or key length. These parameters summarize how content affects work.

### 4.2. Domain values do not always matter to complexity

If an algorithm only checks each value once with a fixed-cost comparison, the specific values may not affect the time bound.

For example, given an array of n 32-bit integers, an algorithm counting elements greater than 0 performs one comparison per element. In a fixed machine-word model, time is \(\Theta(n)\), regardless of whether values are 1, 5, or 100.

However, if the algorithm finds the maximum using arithmetic on arbitrary integers, or compares arbitrary-length strings, the cost of each operation is no longer constant by default. Representation length or the number of characters that must be inspected needs to be examined.

## 5. Value size and representation size

A common mistake is using numeric value as a proxy for input size. In algorithm analysis, size is usually measured by the amount of information needed to represent the input.

A positive integer N has a binary representation of length:

\[
b=\lfloor\log_2 N\rfloor+1
\]

bits. Hence, representation size grows as \(\log N\), not as N.

### 5.1. Looping up to N and the bit length of N

Consider the algorithm:

~~~text
COUNT-UP(N):
    count = 0
    for i = 1 to N:
        count = count + 1
    return count
~~~

If the input representation is a b-bit binary integer, the algorithm executes \(\Theta(N)\) iterations. Because N can be close to \(2^b\), time in terms of input length b can be:

\[
T(b)=\Theta(2^b)
\]

This is exponential time in the number of input bits, even though the program has only a simple loop. If we write only \(\Theta(N)\) without explaining whether N is value or representation length, the reader may misunderstand the growth scale.

### 5.2. Binary encoding and unary encoding

The same integer N can be represented in multiple ways.

- Binary: needs about \(\log_2 N\) bits.
- Unary: needs N symbols.

The algorithm counting from 1 to N takes \(\Theta(N)\) time. If the input is in unary form, this is linear time in representation length. If the input is in binary form, the time is exponential in bit count.

Therefore, when analyzing numerical algorithms, identify the input model and encoding. This is why bit-level analysis is vital for large integers, cryptography, and arithmetic problems.

### 5.3. Fixed-size integers and arbitrary integers

On a standard computer, a 32-bit or 64-bit integer has a fixed representation length. In the RAM model, adding or comparing two machine words is usually treated as \(O(1)\).

For arbitrary-size integers, bit count can grow with the input. Then:

- Adding two b-bit numbers takes time at least proportional to the bits that must be read in standard models.
- Comparison can stop early upon finding a differing bit, yet the worst case needs inspecting many bits.
- Multiplying large integers incurs cost depending on the multiplication algorithm and bit count.
- Memory storing an integer also grows with bit length.

One should not apply the constant-cost machine-word assumption to integers of unbounded length without stating the model clearly.

## 6. String length, characters, and bytes

For text data, "length" can carry multiple meanings:

- Number of bytes in the representation.
- Number of code units.
- Number of Unicode code points.
- Number of user-visible characters (grapheme clusters).

These quantities are not always equal. A Vietnamese character can be represented using multiple UTF-8 bytes; a visible character can consist of multiple combining code points.

If an algorithm iterates over bytes, cost usually depends on byte count B. If an algorithm processes code points, cost depends on code point count and decoding method. If visible characters must be segmented, cost also depends on the Unicode rules used.

For a string of n variable-length characters, if average byte length is s, total data can be close to \(B=ns\). Yet in worst-case analysis, maximum length L or actual total length should be used rather than only the average.

### 6.1. String search example

Suppose there are n string keys and a key must be compared against a query string. If each string comparison may have to read up to L characters, then a comparison costs \(O(L)\). Linearly scanning n keys can require:

\[
T(n,L)=O(nL)
\]

If keys have different lengths \(L_i\), a more detailed model can use the total key length compared:

\[
T=O\left(\sum_{i=1}^{n}L_i\right)
\]

In some cases, the algorithm stops comparing early when the first character differs. Then actual time depends on content and string distribution. The worst-case bound still must account for strings with long common prefixes.

### 6.2. Encoding and I/O example

A file with n lines does not necessarily have size proportional to n if line lengths vary. If total bytes equal B, reading the entire file requires at least time proportional to B in the sequential I/O model:

\[
T_{\text{read}}(B)=\Theta(B)
\]

If only reporting "reading n lines" without stating line lengths, one can overlook costs when one line contains massive content.

With domain data, consider both record count and total bytes. Record count fits describing logical processing counts; byte count fits describing storage, transmission, and reads/writes.

## 7. Running example: analyzing a set of orders

Suppose a system processes a list of orders. Each order contains order ID, customer ID, creation timestamp, amount, and status.

We can classify the quantities as follows:

| Quantity | Group | How used in the model |
|---|---|---|
| n: number of orders | Varying parameter | Dataset scale |
| q: number of report queries | Varying parameter | Workload volume |
| u: number of status updates | Varying parameter | Data maintenance cost |
| L: maximum ID length | Varying parameter if not fixed-bounded | Comparison, hashing, or key storage cost |
| d: number of distinct customers | Varying parameter | Degree of duplication of customer IDs |
| Number of fields per record | Can be fixed | Constant factor if format always has same field count |
| Specific order status | Domain data | Affects filter conditions and branching |
| Amount value | Domain data | Can affect bit-length if big integers are used |
| Creation timestamp | Domain data | Can affect ordering, partitioning, and time-range queries |

Suppose the system needs to count orders per customer.

A simple approach is for each query, iterate over n orders and compare customer IDs. If each ID has maximum length L, the worst-case bound for one query can be \(O(nL)\). For q queries:

\[
T_{\text{scan}}(n,L,q)=O(qnL)
\]

We can build a hash table mapping customer IDs to corresponding order counts. If hashing and comparing a key of length L takes \(O(L)\), building the index can take \(O(nL)\) in a simple model. Afterward, looking up an ID takes expected \(O(L)\) to hash and verify the key, plus result-processing cost.

The model can be written:

\[
T_{\text{index}}(n,L,q)=O(nL+qL)
\]

This is a simple model assuming appropriate expected hash table behavior. If customer IDs have fixed length and are bounded by a constant limit, L can be treated as constant; then both models simplify in terms of n and q.

If keys have arbitrary length, omitting L makes the model incomplete. If customer IDs have fixed length yet the number of distinct customers d varies, d can affect the number of entries in the table and index memory.

This example shows that a domain field such as customer ID is both data content and potentially a size property that must be included in the model.

## 8. Distinguishing algorithm parameters from data values

In source code, a variable name does not determine its analytical role. A variable may hold domain values, indices, sizes, or configuration. We must examine how it is used.

Example:

~~~text
for each order in orders:
    if order.amount >= threshold:
        total = total + order.amount
~~~

In this code snippet:

- n = number of orders is a varying parameter.
- threshold is a configuration parameter; if held constant as n grows, it is a fixed parameter.
- order.amount is domain data.
- The sum total is computation state, not automatically a size parameter.
- If amount is an arbitrary integer, the bit count of amount can become an additional parameter.

If comparisons and additions are executed on fixed-length numbers, each iteration has constant cost and total time is \(\Theta(n)\). If amount has variable bit length and addition takes time proportional to bit count, the model needs an additional parameter b or total bits processed.

### 8.1. Configuration can shift from fixed to varying

Suppose threshold is configured once at startup. Within a single run, it does not change. Yet if we compare multiple deployments with different thresholds, threshold becomes a parameter in the study.

Similarly, thread count P may be fixed when benchmarking on one machine. When studying parallel scalability, P itself becomes the varying parameter to investigate.

Therefore, there is no absolute list of variables that are "always constant". Classification depends on the question and the family of instances we wish to describe.

## 9. Choosing appropriate size quantities

To choose input size, start from the amount of information and work the algorithm processes.

### 9.1. Guiding questions

- How many elements does the algorithm traverse?
- How many relations or edges must be examined?
- How many queries and updates are there?
- What is the maximum length of each key or string?
- How many elements can the output contain?
- How many bytes or bits represent the data?
- Do values have variable length or are they bounded by machine types?
- Does data distribution change the execution path or collision count?

A good size parameter should tie directly to the amount of work or data volume. If two inputs have the same n yet differ greatly in cost due to L or E, keep the additional parameter.

### 9.2. Do not collapse parameters too early

Suppose an algorithm has:

\[
T(n,m)=\Theta(n+m)
\]

If we know \(m\leq n\), we can deduce \(T(n,m)=\Theta(n)\). Yet if the relationship between m and n is unknown, a single-variable conclusion can be wrong.

Similarly:

\[
T(n,m)=\Theta(nm)
\]

cannot be simplified to \(\Theta(n^2)\) without knowing \(m=\Theta(n)\).

Keep the multi-parameter expression first, then analyze scenarios:

- m fixed.
- \(m=\Theta(n)\).
- \(m=\Theta(\log n)\).
- \(m\) larger than n.
- m bounded by a constant.

This approach clarifies assumptions and makes conclusions easier to reuse.

### 9.3. Choosing size by resource type

An algorithm may require different measurements:

| Resource | Quantities that may be needed |
|---|---|
| CPU time | Number of elements, number of operations, number of bits |
| Memory | Stored elements, total bytes, number of structure nodes |
| I/O | Total bytes, blocks read/written |
| Network | Message count, total transmitted bytes, communication rounds |
| Output | Elements or bytes generated |
| Parallel | Work, span/depth, number of processors |

No single n always describes every resource fully. For example, an algorithm might use \(O(n)\) operations yet transmit \(O(n^2)\) bytes if each element is sent to many other nodes.

## 10. Incorporating domain data into average-case and probabilistic analysis

In many applications, running time depends not only on size but also on data distribution.

Examples:

- Linear search depends on the average position of the target element.
- Hash tables depend on key distribution and collisions.
- Search trees can become unbalanced depending on insertion order.
- Filters depend on the proportion of records meeting the condition.
- Compression algorithms depend on repetition level and content structure.

If average-case or expected-case analysis is used, the assumed distribution must be specified. One cannot simply say "real-world data is usually like that" without describing the necessary properties.

### 10.1. Linear search example

Suppose the target value is equally likely to be at every position in an n-element array, and always exists. The average number of comparisons is:

\[
E[C]=\frac{1+2+\cdots+n}{n}=\frac{n+1}{2}
\]

Hence, the average cost is \(\Theta(n)\). If the element may not exist, the probability of that case must be added; an unsuccessful query scans all n elements.

If data frequently has the target near the front, actual average cost may be lower. Yet that conclusion depends on position distribution, not just size n.

### 10.2. Distribution characteristics can become parameters

Some quantities summarizing data:

- d: number of distinct values.
- p: proportion of elements satisfying a condition.
- \(\rho\): load factor of a hash table.
- \(\sigma\): skew or concentration degree of the distribution.
- L: key or string length.
- k: number of returned results.

These parameters can affect average time, collision counts, index capacity, or result size. When they vary substantially across workloads, they should be recorded and analyzed separately.

## 11. How to describe a clear model

A cost model should include parameter definitions before writing formulas.

Example:

> Consider n records, each having a string key of length at most L bytes. The system builds an index once and serves q queries. Data does not change during the query phase. The number of fields in a record is fixed; the cost of hashing or comparing a key is bounded by O(L).

From there we can formulate:

\[
T(n,L,q)=P(n,L)+qQ(n,L)
\]

If building the index requires processing every key once and each query processes one key:

\[
T(n,L,q)=O(nL+qL)
\]

If L is held fixed, the expression simplifies to \(O(n+q)\). If L grows with n, L cannot be eliminated.

A good model should state:

1. Input domain and data structures.
2. Varying parameters and units of measurement.
3. Parameters assumed fixed or bounded.
4. Domain data characteristics that can affect execution paths.
5. Encoding and representation length.
6. Computation model and resource being analyzed.
7. Bound type: best, worst, average, or expected.

## 12. Common classification mistakes

**Treating every variable in code as a varying parameter.** A loop counter may just be internal state; its value is not necessarily an independent dimension of input size.

**Treating every configuration as a permanent constant.** A threshold may be fixed in one run yet vary across systems or workloads.

**Collapsing multiple sizes into n without stating a relationship.** Record count and key length, vertex count and edge count, query count and data size can grow independently.

**Using numeric value instead of representation length.** A very large number may need far fewer bits than its value; an algorithm looping N times can be exponential in the bit count of N.

**Treating every operation on domain data as constant.** Comparing arbitrary-length strings, adding big integers, or reading a long text field has cost depending on length.

**Ignoring data distribution.** Duplicate, skewed, sorted, or shared-prefix data can alter execution paths and average costs.

**Counting only records while ignoring byte volume.** Two datasets with the same n records can have vastly different storage and I/O sizes.

**Eliminating parameters before defining the workload.** Simplification is valid only after proving that the parameter is fixed or has a defined relationship with another parameter.

## 13. Self-check exercises

**Exercise 1.** An algorithm traverses n records and checks k fields in each record. Write the time in terms of n and k. When can it simplify to \(\Theta(n)\)?

**Exercise 2.** A graph has V vertices and E edges. Why can using only V to describe scale be insufficient when analyzing an edge-traversal algorithm?

**Exercise 3.** A program loops from 1 to N, where N is entered as a binary number. If the input has b bits, describe the time in terms of N and in terms of b.

**Exercise 4.** A system stores n customer IDs as strings. Each ID has length at most L bytes. Why can an analysis solely in terms of n omit significant costs?

**Exercise 5.** A configuration has 8 processing threads. In the current benchmark, thread count is held fixed. When studying scalability, what role does thread count play?

**Exercise 6.** A dataset has n transactions yet only d distinct customers. Give a situation where d can affect the memory or time of an index structure.

**Exercise 7.** An algorithm has running time \(T(n,k)=\Theta(nk)\). Analyze the result when k is fixed, \(k=\Theta(\log n)\), and \(k=\Theta(n)\).

### Answer hints

1. Time is \(\Theta(nk)\) if each check takes constant time. It can simplify to \(\Theta(n)\) when k is bounded by a constant independent of n.
2. Because E can vary significantly while V stays fixed. A sparse graph and a dense graph have the same vertex count yet very different edge counts.
3. Time is \(\Theta(N)\) in the value N. With a b-bit binary representation, N can be close to \(2^b\), so time can be \(\Theta(2^b)\).
4. Comparing or hashing each ID may have to process up to L bytes. A more suitable model is \(T(n,L)\), such as an \(O(nL)\) bound for one pass processing all IDs.
5. In a single-configuration benchmark, thread count is a fixed parameter. When studying scalability, thread count becomes a varying parameter P.
6. If building an index mapping customers to transaction lists, the number of main entries can depend on d; the space for linked transaction lists still depends on n. d affects the number of distinct keys and the cost of storing the index part.
7. If k is fixed, time is \(\Theta(n)\). If \(k=\Theta(\log n)\), time is \(\Theta(n\log n)\). If \(k=\Theta(n)\), time is \(\Theta(n^2)\).

## Conclusion

Accurate analysis starts with naming and defining quantities. A fixed parameter is treated as constant only within the scope where it genuinely does not grow with problem size. Varying parameters describe size, structure, and workload. Domain data is the actual content; its characteristics can affect execution paths, representation lengths, distributions, and processing costs.

Keep a multi-parameter model when input dimensions can grow independently, distinguish values from the bits or bytes needed to represent them, and simplify formulas only after stating relationships between parameters clearly. This approach makes conclusions about time, memory, and I/O accurately reflect the problem the algorithm actually solves.
