# Lower bound statements must specify the model and input scope

A statement such as "sorting requires at least Ω(n log n) comparisons" only makes sense when we know which operations the algorithm is allowed to use, which family inputs belong to, and how resources are measured. If each comparison has constant cost in the model under consideration, a bound on the number of comparisons also yields a corresponding time bound. A lower bound is not a number detached from the computation model; it is a proved limit for a problem or an algorithm under specific assumptions.

For example, every sorting algorithm relying purely on key comparisons requires Ω(n log n) comparisons in the worst case when sorting n arbitrary distinct keys. This statement does not say that every way of sorting on every machine requires Ω(n log n) time: counting sort can run in linear time when keys are integers in a small range and the model allows array indexing.

To state a lower bound properly, one must specify at least five components: the problem, the input family and input size, the computation model, the cost metric, and the type of guarantee under consideration. This lesson builds how to identify each component, proves a lower bound using decision trees, and then shows how to read lower bounds in analyses of time, memory, parallel algorithms, and I/O cost.

This lesson belongs to the **Lower Bounds** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

## Learning objectives

After this lesson, you can:

- Explain why lower bounds are always tied to a computation model and input domain.
- Write a lower bound statement specifying the problem, size, model, resource, and guarantee type.
- Distinguish a problem lower bound from a lower bound for a specific algorithm.
- Use decision trees and counting arguments to prove a lower bound for comparison sorting.
- Recognize when changing the model or input restrictions changes the lower bound.
- Distinguish worst-case, average-case, expected, and amortized bounds.
- Interpret lower bounds on time, memory, comparison count, parallel steps, and I/O.

## 1. What does a lower bound say?

A lower bound describes the minimum amount of a resource an algorithm must use to solve a problem correctly in a specified model. If a time lower bound is Ω(f(n)), it means that under the stated conditions, no correct algorithm can always solve the problem with time growing slower than the order of f(n) over the considered scope.

The notation Ω is asymptotic lower bound notation. For nonnegative functions, the statement T(n) = Ω(f(n)) usually means there exist constants c > 0 and n_0 such that:

~~~text
T(n) >= c * f(n), với mọi n >= n_0
~~~

The constant c and threshold n_0 do not have to be the same across models or input families. The Ω notation ignores constant factors and small sizes, but does not ignore the problem's assumptions.

### Problem lower bound versus algorithm lower bound

The following two statements differ:

- **Lower bound of an algorithm:** one specific implementation requires at least Ω(f(n)) time on some inputs or under a certain type of guarantee.
- **Lower bound of a problem:** every correct algorithm in the stated model requires at least Ω(f(n)) resources over the stated input scope and guarantee type.

A problem lower bound is stronger. If one specific algorithm runs in Ω(n^2), that does not prove every algorithm solving the problem requires Ω(n^2). Another faster algorithm may exist.

### A lower bound is not a running-time prediction

A lower bound is a mathematical limit. It does not directly predict actual time on a specific machine. If the lower bound is Ω(n log n), an algorithm running in O(n log n) is asymptotically optimal with respect to that model and cost metric. However, two algorithms of the same order can still differ greatly in constant factors, memory, cache access, or I/O cost.

## 2. Five components of a lower bound statement

A good statement should answer the following five questions.

### 2.1. Which problem is being solved?

State the exact output and correctness conditions. Sorting can mean sorting distinct keys, sorting with duplicate keys, stable sorting, or sorting large records by a key field. Different requirements can change the operations that must be performed.

Similarly, searching can mean finding an element in an unsorted array, searching in a sorted array, searching for a key in a balanced tree, or finding a path in a graph. One cannot use a generic lower bound without specifying the problem.

### 2.2. What are the input family and size?

State which inputs are allowed to appear and what n measures. n can be the number of elements, vertices, edges, bits, characters, or records. For multi-dimensional data, a single parameter might not suffice.

For example, a graph's size is often described by both V (number of vertices) and E (number of edges). An Ω(V+E) bound for reading the entire edge-list representation means something different from an Ω(V^2) bound for an algorithm that must inspect every pair of vertices in a matrix.

The input family must also be stated: all permutations, only sorted sequences, only connected graphs, only sparse graphs, bounded integer keys, or specially structured data. A bound for all inputs is usually stronger than a bound only for a subfamily.

### 2.3. Which computation model is permitted?

The model determines the operations an algorithm may perform and the cost of each operation. For example:

- The comparison model only allows comparing order relations between keys.
- The RAM model usually treats memory cell access, machine word operations, and basic operations as constant cost within word-size limits.
- The bit model measures cost by the number of bits processed, suitable for very large integers or variable-length arithmetic.
- The external-memory model distinguishes internal memory from externally stored data; the main cost can be the number of data block transfers.
- The parallel model specifies the number of processors, communication method, and measurement of work, span, or execution time.

A lower bound in the comparison model is not automatically a lower bound for every RAM model. When a model allows stronger operations, such as using integer keys as array indices, algorithms can exploit information that comparison decision trees do not capture.

### 2.4. Which resource is measured?

The cost term must be made specific. Common quantities include:

- Number of key comparisons.
- Number of RAM operations or machine steps.
- Number of bit operations.
- Number of memory cells or bits of auxiliary memory.
- Number of data block reads/writes.
- Total work and critical-path length in parallel algorithms.

A lower bound on comparison count is not necessarily a lower bound with the same factor for running time if comparisons have varying costs. Nor can a memory lower bound be substituted by a time bound.

### 2.5. Which type of guarantee is considered?

The statement must clarify whether it considers worst-case, average-case over an input distribution, expected over an algorithm's randomness, or amortized cost over a sequence of operations.

For example, expected comparisons are Ω(n log n) must specify which random choices the expectation is taken over and whether the input is fixed or drawn from a distribution. Amortized Ω(f(n)) requires specifying valid operation sequences and how total cost is computed.

## 3. Input size and encoding

Choosing the wrong variable n can make a lower bound algebraically true yet wrong in interpretation.

### Element count is not always input length

An array of n integers, each using b bits, has an input representation length of approximately n*b bits. If b grows with n, bit-processing cost can differ significantly from a model treating each number as one machine word.

For example, adding two b-bit integers requires Ω(b) time in the bit model because the information of the input bits must be read; in a RAM model with sufficiently wide words and machine-word addition as a primitive operation, addition can be counted as O(1) for one word. The two conclusions do not contradict because they use different models.

### Inputs with multiple parameters

For graphs, n can be replaced by V and E. For matrices, the number of rows, columns, and nonzero elements may be needed. For strings, string length and alphabet size may be needed.

If the input is an edge list of V vertices and E edges, merely reading the representation already takes Ω(V+E) time in a model where each item is read at constant cost. Writing the bound only in terms of V can hide the effect of E.

### Input range can change the bound

Sorting n arbitrary distinct keys in the comparison model has an Ω(n log n) bound. But if keys are integers in the range {0,...,K-1}, counting sort can run in O(n+K) time and use O(n+K) space. When K = O(n), this bound is O(n). That does not refute the Ω(n log n) bound of comparison sorting; the algorithm used a different model and key domain.

Therefore, a lower bound must clarify whether inputs can be any permutation, whether duplicate keys exist, whether the value range is bounded, and whether the algorithm is allowed to exploit that structure.

## 4. Several common computation models

### Comparison model

The algorithm only obtains information about key order through comparisons. Each comparison between two distinct keys reveals which key is smaller. The algorithm may not directly inspect bit representations of keys to compute indices or classify by digits.

This model fits when keys are general objects and the only allowed operation to infer order is a comparator. Decision trees are the natural tool for proving lower bounds in this model.

### RAM and word-RAM models

The RAM model abstracts a computer using addressable memory cells and a set of basic operations. Word-RAM assumes a machine word holds w bits and operations on a word have constant cost, within the range of values and addresses representable by that word size.

Lower bounds in word-RAM must state the relationship between w and input size. If w is large enough to hold keys and addresses, direct-access operations can change the difficulty compared to comparison-only models. One should not assume an operation can process arbitrarily long integers in O(1) if the model does not permit it.

### Bit model

The bit model measures work by the number of bits processed. It is important for exact arithmetic, large integers, fractions, polynomials with large coefficients, or encoded data. An algorithm with O(n) arithmetic operations does not necessarily have O(n) bit time if each operation processes numbers whose length grows with n.

### External-memory model

The external-memory model considers data larger than internal memory. Internal memory has capacity M elements, and each transfer between internal memory and storage moves a block of B elements. The main cost metric is the number of I/Os, not CPU operations.

An algorithm may use O(n log n) CPU operations yet only O((n/B) log_{M/B}(n/B)) I/Os, or conversely perform few operations yet make scattered data accesses causing many I/Os. One must measure the resource the system cares about.

### Parallel model

In the parallel model, one must specify the number of processors P, communication cost, and the measured resource. Two common quantities are work W, the total number of operations across all processors, and span D, the number of steps on the longest dependency path if unlimited processors are available.

An algorithm running on P processors cannot be faster than W/P steps because the total work must be performed, and also cannot be faster than D steps because dependencies on the critical path must occur sequentially. Thus the time T_P has the lower bound:

~~~text
T_P >= max(W/P, D)
~~~

This is a bound in the ideal scheduling model. Communication, synchronization, load imbalance, and memory limits can make actual time larger.

## 5. Distinguishing types of guarantees

An expression Ω(f(n)) does not yet state which inputs the bound applies to or what averaging is taken. Common guarantee types need to be separated.

### Worst-case lower bound

Worst-case considers the hardest input in the family of inputs of size n. Let T_A(x) be the cost of algorithm A on input x. A worst-case lower bound has the form:

~~~text
max_{x in I_n} T_A(x) = Omega(f(n))
~~~

where I_n is the valid input family of size n. When proving a problem lower bound, the goal is usually to show that every correct algorithm has an input in I_n forcing it to pay at least on the order of f(n) cost.

### Average-case lower bound

Average-case requires a probability distribution D_n over inputs. The average cost is:

~~~text
E_{x ~ D_n}[T_A(x)]
~~~

An average-case lower bound holds only for the stated distribution. One cannot conclude it holds for all distributions. If D_n concentrates on easy inputs, average cost can be substantially smaller than worst-case.

### Expected lower bound for randomized algorithms

For randomized algorithms, T_A(x,r) also depends on random outcome r. One can fix input x and take expectation over r:

~~~text
E_r[T_A(x,r)]
~~~

Or take expectation over both input and randomness:

~~~text
E_{x ~ D_n, r}[T_A(x,r)]
~~~

One must state clearly which variables the expectation is taken over. A lower bound for all randomized algorithms on worst-case inputs is not synonymous with an average-case lower bound under a specific input distribution.

### Amortized lower bound

Amortized analysis examines the total cost of a valid sequence of operations. If the sequence has m operations, we care about:

~~~text
sum_{i=1}^{m} c_i
~~~

An amortized lower bound must show that sequences of operations within the chosen scope force the total cost to be at least a certain order. A bound for a single isolated operation is not automatically a bound for the amortized cost per operation.

### Comparison table

| Guarantee type | Object of extremum or average | What must be specified |
| --- | --- | --- |
| Worst-case | Most expensive input | Input family I_n |
| Average-case | Average over inputs | Distribution D_n |
| Expected randomized | Average over random choices | Source of randomness and whether input is fixed or random |
| Amortized | Total cost of operation sequence | Set of valid sequences and number of operations m |

## 6. Techniques for proving lower bounds

There is no single technique suitable for all problems. Some common methods are:

### Decision trees and counting possibilities

Model each observable operation as a branch of a tree. If the algorithm must distinguish many different input cases, the tree needs enough leaves to represent the distinct outcomes. Tree height gives a lower bound on the number of observable operations.

### Adversary argument

An adversary answers queries or reveals information in a way that keeps as many possibilities open as possible, until the algorithm is forced to perform enough operations to determine the answer. The adversary must remain consistent with at least one valid input; otherwise, the argument does not prove the bound.

### Information argument

If the algorithm needs to identify one of N possibilities and each observation provides at most b bits of information, at least (log_2 N)/b observations are needed in the appropriate model. One must prove that the possibilities are genuinely distinguishable and that observations do not provide more than the assumed amount of information.

### Reduction

If problem B is at least as hard as problem A, an algorithm solving B faster than the known bound for A can be used to solve A faster via input and output transformations of controlled cost. Then A's lower bound transfers to B.

### Counting mandatory input reads or output writes

If an algorithm must read every element because any element can alter the result, merely reading the input already gives a linear lower bound. Similarly, if the output must write n items, outputting the result already requires Ω(n) write operations in a model where each item is written at constant cost.

Each method relies on a specific observation or cost model. A good lower bound proof must explain why that model covers every permitted algorithm within the scope of the statement.

## 7. Classic example: lower bound for comparison-based sorting

Consider the problem of sorting n arbitrary distinct keys in the comparison model. The algorithm may only ask for comparison outcomes between two keys. We want to prove that every correct algorithm requires Ω(n log n) comparisons in the worst case.

### Decision tree of the algorithm

Each internal node in the tree represents a comparison between two keys. With two distinct keys, the outcome has two possibilities: the first key is smaller or larger than the second key. Each outcome leads to a branch.

A path from root to leaf describes the sequence of comparison outcomes the algorithm received. At a leaf, the algorithm must know the final order of all keys and be able to output the sorted permutation.

### Why are at least n! leaves needed?

There are n! different input permutations of n distinct keys. View each key as an element with a distinct identity, even though key values are used for comparisons. If two different permutations reach the same leaf, the algorithm received the same sequence of comparison outcomes and must output the same permutation of identities. But a single output permutation cannot correctly sort the identities for two different input key orders.

Therefore each permutation must be distinguished at a separate leaf. The decision tree has at least n! leaves.

### From leaf count to height

A binary tree of height h has at most 2^h leaves. If there are at least n! leaves then:

~~~text
2^h >= n!
h >= log_2(n!)
~~~

Using Stirling's approximation:

~~~text
n! = sqrt(2*pi*n) * (n/e)^n * (1 + O(1/n))
log_2(n!) = n*log_2(n) - Theta(n)
~~~

Hence:

~~~text
h = Omega(n log n)
~~~

Height is the maximum number of comparisons on a path. Therefore every comparison sorting algorithm has worst-case comparisons Ω(n log n).

### Accurately scoped lower bound conclusion

The full statement is: **In the comparison model, for inputs consisting of n arbitrary distinct keys and requiring ascending order output, every correct sorting algorithm requires Ω(n log n) comparisons in the worst case.**

This statement does not assert that every algorithm on integers or every RAM model requires Ω(n log n) time. Nor does it say every individual input requires n log n comparisons. The worst-case bound states that for each algorithm there is a hard input within the stated input family.

## 8. Why does counting sort not contradict the lower bound?

Counting sort does not sort by asking only less-than/greater-than relations between pairs of keys. It uses integer key values to index into a counting array. If keys belong to a small range 0 to K-1, the algorithm can count occurrences of each value, compute positions, and write elements to the output.

With n elements and key range K, the time is typically O(n+K). When K = O(n), time is O(n). This is better than Ω(n log n) if one only compares the two function orders.

There is no contradiction because the two statements use different models:

| Property | Comparison sorting | Counting sort |
| --- | --- | --- |
| Permitted information | Key comparison outcomes | Integer values as indices |
| Key domain | Arbitrary distinct keys | Known or bounded finite range |
| Primary cost | Comparisons | Counting and array accesses |
| Typical bound/time | Worst-case Ω(n log n) comparisons | O(n+K) time |

If K is very large relative to n, counting sort may no longer be efficient in time or memory. If keys are general objects that cannot be mapped directly to indices, counting sort's assumptions do not apply.

Radix sort also exploits digit representations of keys and typically has O(d(n+b)) time with d digit passes and base b, depending on implementation. It is not a pure comparison sorting algorithm. Once again, a lower bound must go with its model and data domain.

## 9. Adversary example: finding the maximum element

Consider the problem of finding the maximum element in an array of n distinct numbers, in the comparison model. We prove at least n-1 comparisons are needed.

Every element except the maximum must be proved unable to be the maximum. A comparison between two elements can only eliminate one of the two from candidacy as maximum: the smaller element loses the comparison. Thus, after one comparison, at most one candidate is eliminated.

Initially n elements can all be the largest. To leave only one candidate, the algorithm must eliminate at least n-1 candidates. Therefore at least n-1 comparisons are needed:

~~~text
T_max(n) >= n - 1 = Omega(n)
~~~

A linear scan algorithm, keeping the current maximum and comparing it with each remaining element, uses exactly n-1 comparisons. Hence the lower bound is tight in this model.

### Precise statement

In the comparison model, with inputs consisting of n arbitrary distinct numbers and requiring returning the maximum element, every correct algorithm requires at least n-1 comparisons in the worst case; the linear scan algorithm achieves n-1 comparisons.

This example shows a lower bound can be proved by counting the candidates that must be eliminated. It also shows the output must be specified: finding one maximum differs from sorting the entire sequence.

## 10. Reductions between problems

Reductions use a problem already known to be hard to prove another problem is also hard. Suppose there is a transformation R converting an input of problem A into an input of B, and from B's solution one can recover A's solution.

If the transformation and recovery steps take O(g(n)) time, while an algorithm for B takes T_B time, we can solve A in time:

~~~text
T_A(n) <= O(g(n)) + T_B(size_after_reduction)
~~~

If it is already known that every algorithm solving A requires Ω(f(n)) and the transformation cost is smaller than the order of f(n), then the algorithm solving B must incur a large enough cost so as not to yield an algorithm for A faster than the known bound.

### Conditions to check

1. The transformation must produce a valid input for B.
2. The transformed input size must be bounded in terms of the original size.
3. From B's result, A's answer must be recoverable.
4. Transformation and recovery costs must be counted.
5. The computation model must allow performing the transformation at the assumed cost.

If transformation cost is omitted, a reduction can transfer a wrong lower bound. If the transformed input for B is much larger, the bound in terms of B's size also needs to be carefully converted back to A's size variable.

## 11. Memory lower bounds

Lower bounds are not only for time. We can also ask what minimum number of bits or auxiliary memory cells an algorithm needs to solve a problem.

### Distinguishing input memory, output memory, and auxiliary memory

- **Input memory:** where the data provided to the algorithm is stored.
- **Output memory:** where the result is written; some models allow sequential output without counting the entire output as auxiliary memory.
- **Auxiliary memory:** memory space used by the algorithm beyond input and output according to model conventions.

A space lower bound statement must clarify whether input and output are counted, whether overwriting input is allowed, and whether the algorithm has random access or only sequential reading.

### Lower bounds from information that must be stored

If an algorithm must distinguish N possible states or outcomes at a given point and needs to retain enough information to process the rest, a memory state can encode at most 2^s states if using s bits. If at least N distinct states are required, we have:

~~~text
2^s >= N
s >= log_2(N)
~~~

This is an information-argument template. To apply it, one must prove the states genuinely cannot be merged while still giving correct results on all valid continuations.

### Example where output is not automatically auxiliary memory

Sorting must produce an ordering of n elements, but that does not mean every algorithm necessarily needs Ω(n) auxiliary memory. An algorithm can sort in place using small auxiliary memory while overwriting the input array. If preserving the input, outputting to a separate array, or running in streaming is required, the memory problem has changed.

## 12. Lower bounds in the I/O model

When data is larger than main memory, CPU time may no longer be the dominant resource. The I/O model usually uses three parameters:

- N: number of data elements.
- M: number of elements that can be kept in internal memory.
- B: number of elements transferred in one I/O block.

One read or write of a block of B elements counts as one I/O. The algorithm can process data in internal memory with many CPU operations between transfers, but each access to out-of-memory data pays I/O cost.

### I/O lower bound for sorting

In the standard external-memory comparison sorting model, with internal memory M elements and block size B elements, under typical conditions N >= M >= 2B, the number of I/Os required to sort has a lower bound of the form:

~~~text
Omega((N/B) * log_(M/B)(N/B))
~~~

The expression shows data is transferred in blocks, hence the factor N/B instead of N. The ability to hold M elements in memory allows creating and merging sorted runs; thus base-(M/B) logarithm appears in the number of processing levels.

This is a bound for the external-memory model and comparison-based sorting with assumptions on M, B, and N. One should not apply this expression as a CPU bound for all sorting algorithms in RAM.

### Why must the I/O resource be explicitly stated?

Two algorithms can have similar comparison counts yet different numbers of block reads/writes. Sequential-access algorithms usually exploit block transfers well; random-access algorithms can trigger many block reads despite performing few arithmetic operations.

When stating an I/O lower bound, one must state block size, internal memory capacity, whether data is stored externally, and how each transfer is counted.

## 13. Lower bounds for randomized algorithms

A randomized algorithm may run fast on most random outcomes yet still have some expensive runs. Therefore, when proving a lower bound, one must clarify whether we are talking about maximum time over all random outcomes or expected time.

### Worst-case lower bound over input and randomness

For algorithm A, input x, and random string r, denote cost by T_A(x,r). A common guarantee form is:

~~~text
max_x E_r[T_A(x,r)] = Omega(f(n))
~~~

This means there exists a hard input x such that expected cost over random choices is still at least on the order of f(n). This is a different statement from:

~~~text
E_{x ~ D_n, r}[T_A(x,r)] = Omega(f(n))
~~~

The second statement also depends on the distribution of input x. One must not drop the max or the distribution when interpreting a theorem.

### Yao's principle

Yao's principle is a common tool for proving expected lower bounds for randomized algorithms. The idea is to pick a distribution D on inputs such that every deterministic algorithm has average cost at least L under D. Then every randomized algorithm must also have worst-case expected cost at least L, within the model and conditions of the theorem.

Intuitive argument: a randomized algorithm can be viewed as picking a deterministic algorithm according to a random seed. If the average under D of every deterministic algorithm is no lower than L, mixing deterministic algorithms via randomness cannot make the average lower than L across distribution D. Therefore there must exist at least one input where the expectation over randomness reaches at least L.

When applying Yao's principle, one must state distribution D, the class of deterministic algorithms considered, the cost metric, and minimax conditions. Merely saying "randomness cannot be faster" without giving a distribution and argument is not a proof.

## 14. From lower bounds to asymptotically optimal algorithms

A lower bound tells us the best achievable in the model. An upper bound of a specific algorithm tells us how well that algorithm does. When the two bounds match in order, we have a tight asymptotic conclusion.

For example, with comparison sorting:

~~~text
Lower bound for every algorithm: Omega(n log n)
Upper bound of mergesort:       O(n log n)
Upper bound of heapsort:        O(n log n)
~~~

Hence mergesort and heapsort are asymptotically optimal with respect to worst-case number of comparisons in the comparison model. This does not mean they are identical in memory, stability, locality, or practical running time.

### Three situations when comparing bounds

1. **Lower and upper bounds match:** if the problem has lower bound Ω(f(n)) and an algorithm has upper bound O(f(n)), the optimal asymptotic complexity is Θ(f(n)) in the stated model.
2. **Upper bound does not yet match lower bound:** if the lower bound is Ω(n) yet the best currently known algorithm is O(n log n), one cannot conclude the algorithm is optimal. A better algorithm may exist, or the lower bound proof is not strong enough.
3. **Lower bound is much weaker:** an Ω(n) bound does not prove an O(n^2) algorithm is optimal. It only rules out algorithms faster than linear within the stated scope.

One should not call an algorithm absolutely optimal if optimality is only proved in the comparison model or for one specific cost metric.

## 15. Lower bounds and empirical cost

Empirical measurement helps evaluate an implementation, but does not replace a lower bound proof. A benchmark can show time growing close to n log n on tested data; it does not prove every algorithm in the model requires Ω(n log n).

When comparing theory with experiments:

- Record the data type and value range used.
- Record machine model, word size, memory, and timing method.
- Measure the exact metric the lower bound refers to, such as comparison count or I/O count.
- Separate initialization, data reading, computation, and output writing times when meaningful.
- Test multiple sizes n and multiple representative input shapes.
- Compare growth rates rather than comparing only one small size.

An algorithm may achieve the comparison lower bound yet run slowly due to poor memory access. Conversely, an algorithm with more comparisons can still run faster thanks to cache, vectorization, or reduced branch cost. A lower bound applies only to the metric and model proved.

## 16. Procedure for writing and checking a lower bound statement

Before using an Ω result in a report or algorithm design, complete the following steps:

1. **Write the problem:** describe valid inputs, required output, and correctness condition.
2. **Lock the input family:** all inputs or only a structured class; whether keys are distinct; whether value range is bounded.
3. **Define the size:** n as element count, V and E of a graph, bit length, or a tuple of parameters.
4. **Choose the model:** comparison, RAM, word-RAM, bit, external-memory, streaming, or parallel.
5. **Choose the cost metric:** time, comparisons, bits, auxiliary memory, I/O, work, or span.
6. **State the guarantee type:** worst-case, average-case over a distribution, expected over randomness, or amortized over a sequence.
7. **Choose the proof method:** decision tree, information counting, adversary, reduction, or mandatory data reading.
8. **Check quantifiers:** does the bound apply to all algorithms or one algorithm; for all inputs or existence of a hard input.
9. **Check model conditions:** whether the algorithm is allowed stronger operations, indexing, lookup tables, or external memory.
10. **Compare with upper bounds:** conclude optimality only when an algorithm achieves the same order in the exact same model and metric.

### Reusable statement template

~~~text
Bài toán: [đầu vào, đầu ra và điều kiện đúng].
Họ đầu vào: [mọi đầu vào / họ con cụ thể].
Kích thước: [n, V, E, số bit, ...].
Mô hình: [comparison / RAM / bit / I/O / parallel / ...].
Chi phí: [so sánh / thời gian / bộ nhớ / I/O / work / span].
Bảo đảm: [worst-case / average theo D / expected theo r / amortized].
Kết luận: mọi thuật toán đúng trong phạm vi trên cần Omega(f(size)) [đơn vị].
~~~

If one of the lines above cannot be filled in, the lower bound statement is not yet clear enough to compare or apply.

## 17. Common mistakes when stating lower bounds

- **Omitting the model:** saying all sorting algorithms require Ω(n log n) time without restricting to the comparison model.
- **Not stating the input family:** using a bound for all permutations to conclude about a sorted or specially structured input set.
- **Using the wrong size:** measuring n as element count while encoding length or bit length of each element also grows.
- **Confusing an algorithm's bound with a problem's bound:** an O(n^2) implementation does not prove the problem requires Ω(n^2).
- **Confusing worst-case with average-case:** an average-case bound depends on input distribution; a worst-case bound needs no distribution.
- **Confusing expected with amortized:** expected averages over a random variable; amortized bounds total cost of an operation sequence.
- **Not stating the cost metric:** comparison count, CPU time, I/O, and memory are different resources.
- **Omitting reduction cost:** input transformation can invalidate the bound if post-transformation cost or size is not controlled.
- **Concluding optimality too early:** having only lower bound Ω(n) and upper bound O(n log n) is not enough to conclude Θ(n log n).
- **Using empirical results as a proof:** benchmarking on finite data does not prove a lower bound for all algorithms.

## 18. Self-check exercises

### Exercise 1: Rewriting the statement

The following statement is not clear enough: "Searching requires Ω(n) time." Identify the missing information.

**Suggested answer:** must specify what structure is searched, whether data is sorted, whether the query checks key existence, whether n measures element count or representation length, what operations the model allows, and whether the bound is worst-case or average-case. In an unsorted array under a model reading one element at a time, finding a key can require Ω(n) in the worst case; in a sorted array one can use binary search with O(log n) comparisons.

### Exercise 2: Maximum-finding lower bound

In the comparison model, why does finding the maximum element among n elements require at least n-1 comparisons?

**Suggested answer:** initially every element can be the maximum. One comparison eliminates at most one candidate because the smaller element cannot be the maximum. n-1 candidates must be eliminated. Linear scan achieves exactly n-1 comparisons, so the bound is tight.

### Exercise 3: Counting sort

Counting sort runs in O(n+K) for n integer keys in the range 0 to K-1. Does this refute the Ω(n log n) bound for comparison sorting?

**Suggested answer:** no. Counting sort uses key values as indices and does not belong to the pure comparison model. Moreover, the key range is bounded by K. The comparison sorting lower bound statement does not cover algorithms directly exploiting the value range.

### Exercise 4: Parallel lower bound

An algorithm has work W and span D, running on P processors. State two reasons why time cannot be smaller than max(W/P,D).

**Suggested answer:** P processors perform at most P units of work per step so at least W/P steps are required; operations on the longest dependency path must be executed sequentially so at least D steps are required.

### Exercise 5: Checking tightness

A problem has lower bound Ω(n log n) in the comparison model and has an algorithm running in O(n log n) comparisons. What can be concluded?

**Suggested answer:** the algorithm achieves asymptotic optimality in worst-case number of comparisons within the comparison model and the input scope of the lower bound. One cannot automatically conclude it is optimal in memory, I/O, or time across all models.

## Conclusion

A lower bound is always a conditional statement. To understand an Ω result properly, one must specify the problem, input family, size and encoding, computation model, cost metric, and guarantee type. Omitting one of these components can cause us to apply a theorem outside its scope.

Decision trees prove that sorting n arbitrary distinct keys by comparison requires Ω(n log n) comparisons in the worst case: an algorithm must distinguish n! permutations, so a binary tree needs at least n! leaves and height at least log_2(n!). Counting sort does not contradict this bound because it uses a different model and key range.

The same principles apply to memory, I/O, and parallel lower bounds. Only when lower and upper bounds match within the same model, same input family, and same cost metric can we conclude tight asymptotic complexity and that the algorithm achieves optimality within that scope.
