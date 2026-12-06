# Learning path and connections to mathematics, data structures, and algorithm design

Algorithm analysis is building systematic arguments about the correctness and cost of a solution as input size changes. Cost is usually examined through execution time and memory usage; in special environments, we must also consider I/O operation count, parallelism, and measurements on real hardware.

The **Computer Science Algorithm Analysis** course connects three important bodies of knowledge: mathematics provides the language and proof tools; data structures determine storage methods and operation costs on data; algorithm design produces methods to solve problems. Algorithm analysis uses those tools to explain why a solution is correct, how its cost grows, and which constraints it fits.

This lesson helps you identify prerequisite knowledge, understand relationships among related subjects, and follow a verifiable learning sequence. The focus is learning how to move back and forth between problems, solutions, proofs, cost models, and empirical evidence.

## 1. What questions does algorithm analysis answer?

When given an algorithm, do not start with the sole question “does it run fast or slow?”. Break the issue into interrelated questions:

1. **Does the algorithm solve the problem correctly?** Inputs, outputs, conditions, and boundary cases must be clearly defined.
2. **How many resources does it need?** We need models for operation count, time, memory, or data exchange count as a function of input size.
3. **How does the cost grow?** Asymptotic notation helps describe trends when inputs are large, while allowing comparison of solutions with different growth rates.
4. **Is there any better limit?** Lower bounds help determine whether an algorithm can still be significantly improved; complexity theory studies the difficulty of entire problem classes.
5. **Does the solution fit the runtime environment?** Hardware, memory, I/O, parallelism, and actual data sizes can change the best choice.

These questions form a cycle. We design a solution, prove it correct, analyze cost, compare against known limits, and test in a real environment. If results do not meet requirements, we return to choose another data structure or design.

## 2. Essential foundations

You do not need to master every branch of mathematics before starting. However, several skills appear frequently in nearly every chapter of algorithm analysis.

### 2.1. Discrete mathematics and proof thinking

Discrete mathematics provides the most important tools:

- **Propositional logic and quantifiers:** accurately read conditions like “for all”, “there exists”, “if and only if”.
- **Sets, relations, and functions:** describe input domains, algorithm states, and mappings from inputs to outputs.
- **Mathematical induction:** prove correctness of recursive algorithms, loops, and formulas in terms of input size.
- **Combinatorics and counting:** count cases, configurations, or operations.
- **Inequalities and summations:** bound operation counts, simplify loop sums, and analyze growing sequences.
- **Graphs:** model networks, relationships, and path, connectivity, and flow problems.

Two common proof techniques are direct proof and proof by induction. Direct proof transforms initial conditions to deduce the conclusion. Induction proves a statement holds in a base case, then proves that if it holds at one size it also holds at the next size.

For example, to prove the sum:

\[
1+2+\cdots+n=\frac{n(n+1)}{2},
\]

we check the case \(n=1\). Then assume the formula holds for \(n\), add \(n+1\) to both sides, and obtain the formula for \(n+1\). This style of reasoning also appears when proving a recursive algorithm properly handles inputs of size \(n\).

### 2.2. Algebra, functions, logarithms, and sequences

Complexity analysis usually reduces cost to a function \(T(n)\) or \(S(n)\), where \(n\) is input size. You need to read and manipulate algebraic expressions, compare growth rates, understand exponents and logarithms, and evaluate sums of sequences.

Several basic relationships are very useful:

\[
1+1+\cdots+1=n,
\]

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=\Theta(n^2),
\]

\[
1+2+4+\cdots+2^k=2^{k+1}-1=\Theta(2^k),
\]

and:

\[
\log_2 n
\]

is the approximate number of halvings needed to reduce a quantity from \(n\) down to constant size.

These relationships explain why nested loops often produce quadratic operation counts, doubling or halving loops often relate to logarithms, and an algorithm dividing a problem into smaller parts can lead to a recurrence relation.

### 2.3. Basic probability and statistics

Probability becomes necessary when an algorithm uses random choices or when we analyze input data under a distribution. Common concepts include random variables, expectation, conditional probability, and total probability.

You also need to distinguish three concepts:

- **Average-case analysis over inputs:** examines average cost over a stated input distribution.
- **Expected-case analysis of randomized algorithms:** examines expectation over the algorithm's random choices, potentially also depending on the input.
- **Amortized analysis:** examines total cost of a sequence of operations to derive average cost per operation in the sequence; this analysis does not require probabilistic assumptions.

Distinguishing these concepts properly helps avoid calling every “average” result the same kind of analysis.

### 2.4. Programming and machine models

You should be proficient in at least one programming language, knowing how to use functions, loops, recursion, arrays, references, or pointers at the necessary level. The goal is to read pseudocode and determine which operations execute how many times.

Additionally, one needs a basic understanding of memory, cache, data access, and read/write costs. A mathematical model may treat one operation as a unit cost, yet real machines have many kinds of operations with different timings. When analyzing I/O or measuring empirically, system understanding helps interpret results more accurately.

## 3. Relationships among mathematics, data structures, and algorithm design

These three fields answer different parts of the same problem.

~~~text
[Toán học và mô hình]
       | cung cấp công cụ đếm, bất đẳng thức, chứng minh
       v
[Thiết kế thuật toán] <----> [Cấu trúc dữ liệu]
       |                          |
       | tạo ra lời giải           | quyết định cách lưu trữ,
       | và các bước xử lý         | truy cập, cập nhật dữ liệu
       +------------+-------------+
                    v
          [Phân tích thuật toán]
                    |
          chứng minh đúng, mô hình
          chi phí và so sánh giới hạn
                    v
       [Đo thực nghiệm và lựa chọn]
~~~

This diagram shows mutually supporting relationships, not isolated subjects. A data structure can change algorithm design; a new algorithm can demand a specialized data structure; mathematics provides ways to prove and compare costs for both.

### 3.1. Mathematics provides analysis tools

When counting loops, we use summations and inequalities. When analyzing recursion, we solve recurrence relations. When proving an algorithm correct, we use logic and induction. When analyzing randomized algorithms, we use probability and expectation.

Mathematics does not choose a solution to the problem on its own. It helps express hypotheses precisely, prove conclusions, and verify whether a cost bound is valid.

### 3.2. Data structures determine operation costs

The same logical operation can have different costs depending on how data is organized.

| Data structure | Typical operation | Common cost and conditions |
|---|---|---|
| Array | Indexed access | \(O(1)\) with direct index access |
| Unsorted array | Search for a value | \(O(n)\) in the worst case |
| Sorted array | Binary search | \(O(\log n)\), requires order and efficient index access |
| Linked list | Search element by value | \(O(n)\); inserting after a referenced node or deleting given the predecessor can be \(O(1)\) |
| Balanced search tree | Search, insert, delete | Usually \(O(\log n)\) since height is kept logarithmic |
| Hash table | Search, insert, delete | Usually expected \(O(1)\) under suitable hash-function and load-factor assumptions |
| Priority queue using binary heap | Get highest-priority element | \(O(1)\) to peek top element; \(O(\log n)\) to extract or insert |

The cost levels in the table depend on implementation and assumptions. For instance, a hash table does not guarantee every operation is always \(O(1)\) in the worst case. When using a data structure, you must understand the conditions required to achieve the stated cost.

Therefore, studying data structures and algorithm analysis should go together. Studying operations without considering cost misses why the structure is useful; studying only complexity notation without understanding how data is stored makes building accurate models difficult.

### 3.3. Algorithm design creates problem-solving strategies

Algorithm design studies how to turn a problem into executable steps. Common strategies include:

- **Brute force:** examines possibilities according to an exhaustive rule; easy as a baseline yet can be expensive.
- **Divide and conquer:** splits the problem into subproblems, solves them, and combines results.
- **Greedy:** makes a local choice according to a defined criterion; must prove that choice leads to a correct solution.
- **Dynamic programming:** stores subproblem results when overlapping subproblems and suitable optimal substructure exist.
- **Backtracking and branch and bound:** builds solutions incrementally, pruning branches that cannot yield the desired solution.
- **Randomization:** uses random choices to simplify or improve an algorithm's behavior.

Algorithm analysis evaluates each strategy on two fronts. First, we must prove the strategy produces correct results. Next, we determine the number of states, operations, memory, or other resources the strategy needs.

No single strategy is always best. Choice depends on problem structure, input limits, output requirements, and execution environment.

## 4. Learning path in dependency order

A sensible learning sequence goes from modeling and proofs to analysis techniques, then expands to advanced resource models and evaluation methods. The table below describes goals and deliverables you should be able to produce yourself at each stage.

| Stage | Core content | Target outcome |
|---|---|---|
| 1. Problem modeling | Input size, data domain, output, assumptions | Write clear specifications and identify quantities to measure |
| 2. Correctness | Loop invariants, induction, arguments for recursion | Prove the algorithm returns valid results |
| 3. Operation counting | Basic statements, single and nested loops, sums | Form cost functions from pseudocode |
| 4. Asymptotic notation | \(O\), \(\Omega\), \(\Theta\), comparing functions | Prove upper, lower, and tight bounds |
| 5. Recursion and recurrences | Recurrences from divide-and-conquer, recursion trees, solution methods | Form and solve recurrences for familiar algorithms |
| 6. Data structures and design | Arrays, lists, trees, heaps, hash tables, graphs; design strategies | Choose suitable storage and strategy, then analyze cost |
| 7. Advanced analysis | Amortization, probability, and randomized algorithms | Analyze operation sequences or expected costs under assumptions |
| 8. Limits and difficulty | Lower bounds, optimality, complexity classes | Compare algorithms against problem limits |
| 9. Execution models | Parallel algorithms, I/O cost, empirical measurement | Evaluate solutions in environments with specific resource constraints |

This order is a knowledge-dependency path, not a rigid schedule. You can revisit discrete mathematics or data structures when encountering a new technique. For example, graph analysis needs graph representations; randomized algorithm analysis needs probability; amortized analysis needs a sequence of operations on a data structure.

### Stage 1 — Specification and modeling

Before counting operations, identify:

- What do inputs consist of and which sizes grow?
- What conditions must the output satisfy?
- Are there assumptions on the data, such as a sorted array or non-negative weights?
- Are we measuring time, memory, read/write counts, or another quantity?

An algorithm can take multiple input parameters. For example, a graph algorithm can depend on vertex count \(V\) and edge count \(E\). Writing \(T(V,E)\) is then usually more accurate than forcing every cost into a function of one variable.

### Stage 2 — Proving correctness

A fast yet wrong solution is not an algorithm that solves the problem. For loops, loop invariants help describe what always holds before and after each iteration. For recursion, we usually prove base cases and the inductive step.

For example, in binary search, an invariant can be: if the target value exists in the array, it remains within the segment under consideration. Each step eliminates half the segment yet must preserve the invariant. When the segment is empty, we can conclude the value does not appear.

### Stages 3 and 4 — From pseudocode to growth rate

Start by counting how many times operations execute, then use asymptotic notation to simplify the expression.

Example:

~~~text
for i = 1 to n:
    thực hiện một thao tác hằng số

for j = 1 to n:
    for k = 1 to n:
        thực hiện một thao tác hằng số
~~~

The first loop executes \(n\) times. The next pair of loops executes \(n^2\) times. Total operation count has the form:

\[
T(n)=a n+b n^2+d,
\]

with constants depending on the counting model, where \(b>0\) because the nested loop executes a positive-cost operation. When \(n\) is sufficiently large, this expression has upper and lower bounds of the same order \(n^2\), so \(T(n)=\Theta(n^2)\).

It is important to preserve the counting argument before simplifying. Looking only at line count or loop count without checking loop ranges can lead to wrong conclusions.

### Stage 5 — Recursion and recurrence relations

When an algorithm calls itself on smaller inputs, cost is usually described by a recurrence relation.

For example, binary search continues processing only half the segment after each step:

\[
T(n)=T(n/2)+O(1).
\]

After about \(\log_2 n\) halvings, the remaining segment size reaches a constant level. Hence, running time is \(O(\log n)\).

For merge sort, two halves are sorted recursively and then merged in linear time:

\[
T(n)=2T(n/2)+O(n).
\]

Solving this recurrence yields \(O(n\log n)\). Examples like this show how the mathematics of sequences, logarithms, and induction connect directly to algorithm design.

### Stages 6 and 7 — Data structures, amortization, and probability

After learning how to analyze a single operation, move to sequences of operations. An individual operation may cost a lot, yet the whole sequence has a low average cost per operation. This motivates amortized analysis.

For example, dynamic arrays must sometimes allocate larger memory and copy existing elements. A single append can take \(O(n)\), yet if capacity grows geometrically, total cost of \(m\) consecutive appends is \(O(m)\). Therefore, amortized cost per append is \(O(1)\) under the standard capacity-growth model.

When an algorithm has random choices or input data is described by a distribution, probability and expectation help analyze cost. One must state clearly whether randomness comes from the input or from the algorithm itself.

### Stages 8 and 9 — Limits and execution environments

Once you have an upper bound for an algorithm, ask whether the problem has a known lower bound. If the algorithm's upper bound matches the problem's lower bound in the same model, we have evidence that the algorithm achieves asymptotic optimality under that model.

Finally, extend the model to multiple processors, data larger than main memory, and empirical measurement. These models require additional quantities such as total work, critical path, number of data blocks to read/write, and actual measured time.

## 5. A running example: finding a value in a dataset

The problem of finding a value among \(n\) elements shows how mathematics, data structures, design, and analysis connect.

Suppose we need to find value \(x\) in an array.

### Case A: Unsorted array

We can scan sequentially from start to end:

~~~text
for i = 0 to n - 1:
    if A[i] == x:
        return i
return NOT_FOUND
~~~

The algorithm is simple and requires no data ordering. In the worst case, it checks \(n\) elements, so time is \(O(n)\). Auxiliary memory is \(O(1)\).

### Case B: Sorted array

If the array is sorted and allows indexed access, we can use binary search. Each step compares the middle element with \(x\), then keeps the half-segment that could contain the result.

~~~text
left = 0
right = n - 1

while left <= right:
    mid = left + (right - left) // 2

    if A[mid] == x:
        return mid
    if A[mid] < x:
        left = mid + 1
    else:
        right = mid - 1

return NOT_FOUND
~~~

The invariant is that if \(x\) is in the array, its position lies within the range from **left** to **right**. Because the array is ordered, comparing at the middle allows discarding half the range without mistakenly discarding the position containing \(x\).

Range length halves roughly after each iteration. Hence, iteration count is \(O(\log n)\). The algorithm uses \(O(1)\) auxiliary memory in this iterative implementation.

### Case C: Unsorted data with many queries

If searching only once, sorting the whole array may not be worthwhile. Yet if many queries must run on the same data, we can consider sorting once and then using binary search many times.

With \(q\) queries:

- Linear scanning for each query has worst-case total cost \(O(qn)\).
- Sorting once then binary searching costs \(O(n\log n+q\log n)\), if using a sorting algorithm with that time bound.

Comparing the two expressions helps us recognize potential savings when query count is large enough. However, practical decisions also depend on constants, whether data changes between queries, order-maintenance cost, and update requirements. If data undergoes frequent insertions or deletions, a dynamic data structure may fit better.

Through this example:

- Mathematics explains halving and step counting.
- Data structures determine indexed access capability and order maintenance.
- Algorithm design chooses linear scan, binary search, or preprocessing.
- Correctness proofs verify not missing the target position.
- Complexity analysis compares costs in terms of \(n\) and \(q\).

## 6. Analytical perspectives to learn to distinguish

An important part of the learning path is knowing precisely what you are proving. The terms below are related yet cannot be interchanged arbitrarily.

### 6.1. Best, worst, and average cases

With the same algorithm, operation count can vary by input data:

- **Best case:** smallest cost among inputs of the same size.
- **Worst case:** largest cost among inputs of the same size.
- **Average case:** expected cost under a specified input distribution.

For example, linear search may find the element right at the first position, yet in the worst case must check the entire array. An average-case result is meaningful only when assumptions about the target's position or distribution are stated clearly.

### 6.2. Upper bound, lower bound, and tight bound

- \(O(g(n))\) denotes an asymptotic upper bound.
- \(\Omega(g(n))\) denotes an asymptotic lower bound.
- \(\Theta(g(n))\) denotes upper and lower bounds of the same order.

Upper bounds are usually used to describe algorithms. Lower bounds can be proved for a problem in a given computation model. When the two bounds match, we can conclude the growth rate is asymptotically optimal in the stated model and assumptions.

### 6.3. Amortized analysis and probabilistic analysis

Amortized analysis controls the total cost of a sequence of operations. A single operation can be expensive, yet total cost over the whole sequence remains well bounded. Three common methods are aggregate, accounting, and potential methods.

Probabilistic analysis uses expectation or probability to describe behavior under an input distribution or random choices. One must not automatically use an expected result to claim every run has the same cost.

### 6.4. Problem complexity

Analyzing an algorithm answers questions about a specific solution. Complexity theory studies the resource levels needed to solve problems or problem classes in a computation model.

For example, class \(P\) consists of decision problems solvable in polynomial time on a deterministic computer in the standard model. Class \(NP\) consists of decision problems for which a candidate solution can be verified in polynomial time. These concepts broaden the question from “how much does this algorithm cost?” to “within what resource limits can this class of problems be solved?”.

## 7. When to extend to parallelism, I/O, and empirical measurement?

Sequential time notation does not fully describe every computation environment.

### Parallel algorithms

When multiple processors are available, distinguish:

- **Work:** total number of operations performed by all processors.
- **Span (critical path):** length of the longest dependency path, i.e., minimum ideal time if enough processors are available and certain coordination overheads are ignored.

Increasing processor count does not guarantee time decreases proportionally. Data dependencies, synchronization, communication, and non-parallelizable work all affect speedup.

### I/O cost

For data larger than main memory, the cost of reading and writing data blocks can matter more than in-memory operations. The I/O model usually considers the number of block transfers between external and internal memory. Then, an algorithm scanning data sequentially can have an advantage over one accessing randomly, even if their operation counts are similar.

### Empirical measurement

Measuring running time helps inspect constants, memory behavior, and environmental effects. A useful measurement needs to:

- Use representative datasets and state input sizes clearly.
- Compare algorithms under the same environment and conditions.
- Run repeatedly, examine variability, and avoid concluding from a single run.
- Separate data preparation time from processing time if the comparison goal requires it.
- Record machine configuration, program version, and conditions that may affect results.

Theoretical analysis and empirical measurement complement each other. Theory explains trends as size grows and model assumptions; experiments show how a specific implementation behaves in a specific environment.

## 8. How to study and self-test after each topic

To avoid merely memorizing formulas, use the same workflow for every algorithm:

1. **State the problem:** identify inputs, outputs, and conditions.
2. **Write the solution:** use pseudocode clear enough to identify loops, recursion, and data structures.
3. **Prove correctness:** state invariants, base cases, or condition-preservation arguments.
4. **Choose a metric:** time, memory, work, span, or I/O.
5. **Build the cost model:** count operations or set up recurrence relations.
6. **Prove bounds:** state constants, thresholds, or assumptions needed when using asymptotic notation.
7. **Compare options:** weigh input limits and practical requirements.
8. **Experiment:** measure on appropriate data and explain differences between model and results.

After each stage in the path, you should produce a small deliverable yourself:

- After math and proofs: write one induction proof and one inequality proof.
- After loops: convert several code snippets into operation-counting functions.
- After asymptotics: prove or refute \(O\), \(\Omega\), \(\Theta\) claims.
- After recurrences: set up a recurrence from recursive code and solve it.
- After data structures: compare the cost of the same task on two structures.
- After amortization and probability: state clearly the assumed operation sequence or distribution.
- After lower bounds: explain whether a bound applies to an algorithm, a problem, or a model.
- After experiments: write a report with data, measurement conditions, and conclusion limits.

## 9. Common study mistakes

**Memorizing complexity tables without understanding assumptions.** An operation can have different costs depending on data structure, implementation, and computation model. Always ask what condition makes the conclusion true.

**Skipping correctness proofs.** Analyzing a wrong algorithm only tells the cost of a solution that fails requirements. Verify the algorithm is right before optimizing it.

**Equating \(O\) with actual running time.** \(O(n\log n)\) does not directly tell how many seconds a program takes to run. Constants, memory, I/O, and environment all have influence.

**Confusing amortized analysis with probabilistic average.** Amortization controls cost over an operation sequence; probabilistic average analysis relies on a distribution. State the method and assumptions clearly.

**Learning only one design strategy.** Brute force, divide and conquer, greedy, dynamic programming, and randomization fit different problem structures. Start from problem characteristics and prove the choice instead of applying one pattern everywhere.

**Reading measurements without recording conditions.** A timing number lacking input data, machine configuration, and measurement method is insufficient to conclude which algorithm is generally better.

## 10. Self-check exercises

### Exercise 1 — Identifying mathematical foundations

An algorithm has a loop running \(n\) times and at each iteration performs an operation costing \(i\) units of work, where \(i\) is the loop index. Write the total cost and state which mathematics is needed to simplify it.

**Hint:** The sum has the form \(1+2+\cdots+n\). Use the arithmetic series sum formula to derive the growth order.

### Exercise 2 — Data structures and conditions

You need to find a value in a collection of \(n\) elements. Compare an unsorted array, a sorted array, and a hash table. For each option, state typical search cost and conditions to achieve that cost.

**Hint:** Unsorted arrays require scanning; sorted arrays can use binary search; hash tables usually have constant expected search when hashing and load-factor assumptions hold.

### Exercise 3 — Proving before measuring

An algorithm loops until the search interval halves. Why is the loop count \(O(\log n)\)? What invariant can be used to prove the algorithm still retains the position containing the result?

**Hint:** After \(k\) steps, interval size is at most \(n/2^k\). The invariant needs to ensure that if the result exists, it remains inside the interval under consideration.

### Exercise 4 — Choosing an analysis perspective

An append to a dynamic array must sometimes allocate a new array and copy all old elements. Why can the cost of a single append be \(O(n)\), while amortized cost per append can still be \(O(1)\)?

**Hint:** Examine the total cost of a sequence of appends when capacity grows geometrically. Distinguish the cost of an isolated operation from the total cost of the entire sequence.

### Exercise 5 — Theory and experiment

Two algorithms have the same asymptotic time order yet measurement results differ significantly on the current dataset. Name at least three factors that could explain the difference and propose how to check.

**Hint:** Examine constants, memory access, I/O, data size and distribution, implementation, runtime environment, and measurement methodology.

## 11. Path completion criteria

You can consider yourself to have mastered the foundations of algorithm analysis when you can do the following independently without relying on pre-made formula tables:

- Read a problem statement and accurately identify input sizes and assumptions.
- Write pseudocode and explain why the algorithm returns correct results.
- Count operations in loops, nested loops, and recursive algorithms.
- Use inequalities, summations, logarithms, and induction to prove bounds.
- Choose data structures based on required operations and corresponding costs.
- Distinguish a bound of an algorithm from a bound of a problem, and distinguish upper bounds from tight bounds.
- Recognize when amortized, probabilistic, parallel, or I/O analysis is needed.
- Design controlled measurements and present the limits of the results.

Learning algorithm analysis is learning how to reason from problem requirements to solution selection and cost evidence. Mathematics helps prove and count; data structures determine operation costs; algorithm design creates solution methods; analysis connects them into a grounded evaluation. Once you grasp those relationships, you can evaluate a solution by input scale and execution conditions, rather than relying only on an impression that code runs fast or slow.
