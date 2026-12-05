# Algorithms, implementations, and programs running on real hardware

When solving a problem using a computer, we often say that we “write an algorithm” or “run a program”. These two things are closely related yet not identical. An **algorithm** describes a finite, unambiguous method to turn inputs into results. An **implementation** translates that method into concrete data structures, statements, and operations in a programming language. A **program running on real hardware** is the result of the software and hardware system executing that implementation with specific data, resources, and environment.

Algorithm analysis studies correctness and the amount of resources needed as input size changes. Analyzing an executing program must also consider how data is represented, the cost of machine operations, memory, the operating system, the compiler or interpreter, and hardware characteristics. Distinguishing these layers helps us choose the right method, implement that method, and evaluate performance on a sound basis.

## 1. Three layers to distinguish

### 1.1. Algorithm: the method for solving the problem

An algorithm specifies a sequence of steps to solve a class of problems. An algorithm description needs to clarify:

- **Input:** what data is provided and the validity conditions of the data.
- **Output:** the result to produce, including how to handle cases with no solution.
- **Processing steps:** each step must be clear enough to be executed without guessing intent.
- **Termination:** the algorithm must terminate after a finite number of steps for every input in the committed domain.
- **Correctness:** upon termination, the result must satisfy the problem specification.

For example, the problem of finding a value `x` in a sequence `A` can be solved by linear search: checking each element in turn until `x` is found or the sequence ends. This method does not require the sequence to be sorted.

An algorithm is often described using structured natural language, flowcharts, pseudocode, or mathematical notation. The description does not necessarily depend on the syntax of a specific programming language.

### 1.2. Implementation: realizing the algorithm

Implementation is deciding how to represent and organize the steps of the algorithm in a programming environment. The programmer must choose:

- Data types for inputs, outputs, and intermediate variables.
- Data structures for storing and accessing information.
- Control flow using loops, function calls, recursion, or conditional structures.
- Memory management, error handling, and edge cases.
- Libraries, I/O interfaces, and built-in platform components.

One algorithm can have multiple implementations. For instance, a list of elements can be stored in a contiguous array or a linked list. Both can support sequential traversal, yet the costs of indexed element access, memory allocation, and processor cache utilization can differ.

Conversely, the same piece of code can be translated by a compiler or runtime environment into different machine instructions depending on tool version, optimization flags, and target architecture. Therefore, source code is only part of the performance story.

### 1.3. Running program: behavior in a specific environment

When a program is executed, instructions are processed together with actual data on a specific system. Completion time and memory usage can depend on:

- The processor, core count, clock frequency, and supported instruction set.
- The capacity and speed of cache levels, RAM, and storage devices.
- The operating system, scheduler, load from other processes, and resource allocation policies.
- The compiler, interpreter, virtual machine, libraries, and runtime configuration.
- The input data distribution, initial state, and required I/O operations.

Hence, one must distinguish the question “how many steps does the algorithm take as a function of input size?” from “how many seconds does this program take on the machine under test?”. The first question is typically answered by an analytical model; the second needs measurement or estimation in a specified environment.

## 2. From problem to executing program

The process of solving a problem typically goes through the following steps:

1. **Problem specification:** determine inputs, outputs, data limits, and validity conditions.
2. **Algorithm design:** choose a solution method and reason about correctness.
3. **Analysis:** estimate the number of operations, memory, and important resources as a function of input size.
4. **Implementation design:** choose data types, data structures, libraries, and program organization.
5. **Compilation or execution preparation:** convert source code into a form the runtime environment can execute; for interpreted languages or virtual machines, specific steps may vary.
6. **Execution and testing:** run the program on representative data, boundary data, and large data.
7. **Measurement and refinement:** identify resource-heavy points, make targeted changes, and re-measure.

```text
Bài toán và đặc tả
        |
        v
Thiết kế thuật toán ----> Lập luận tính đúng đắn
        |
        v
Phân tích thời gian và bộ nhớ
        |
        v
Cài đặt bằng ngôn ngữ lập trình
        |
        v
Biên dịch / thông dịch / môi trường chạy
        |
        v
CPU, bộ nhớ, hệ điều hành và thiết bị I/O
        |
        v
Kết quả thực thi và số liệu đo
        |
        +----> Phân tích, điều chỉnh và đo lại
```

These steps can be iterative. Measurement results may show that a cost assumption was unsuitable, a data structure was inappropriate, or part of the specification was unhandled. When that happens, return to the design or implementation step while preserving correctness requirements.

## 3. Specification and correctness of an algorithm

Performance analysis is only meaningful when the program solves the problem correctly. Before counting operations, we must determine precisely what counts as a valid result.

### 3.1. Inputs, outputs, and preconditions

A specification can be described using preconditions and postconditions:

- **Preconditions** state what must be true before the algorithm starts, for example that the array is sorted in ascending order.
- **Postconditions** state what must be true when the algorithm finishes, for example if the target value is in the array then return a position containing that value; if absent then return a value indicating not found.

An algorithm may be correct on one input domain yet wrong if used outside that domain. Binary search is a classic example: assuming the sequence is sorted is part of the precondition. If this assumption is ignored, the program can return wrong results even though every comparison and index update is syntactically valid.

### 3.2. Loop invariants

A loop invariant is a predicate that is always true at specified points in every iteration. To use an invariant to prove correctness, we usually prove three things:

1. **Initialization:** the invariant holds before the first iteration.
2. **Maintenance:** if the invariant holds before an iteration and the iteration executes, it still holds after that iteration.
3. **Termination:** when the loop stops, combining the invariant with the stopping condition implies the postcondition.

For example, in linear search over indices from `0` to `n - 1`, after checking the first `i` elements without finding `x`, the invariant is: “no element in the range from `0` to `i - 1` equals `x`”. When reaching the end of the array, the invariant lets us conclude that `x` does not appear in the sequence.

### 3.3. Termination

Proving correctness must also prove that the algorithm terminates. For a loop, one can find a non-negative integer quantity, called a variant function, such that it decreases strictly after every iteration and cannot decrease forever. For example, in an algorithm reducing `n` toward 0, the current value of `n` can be the variant quantity if each step reduces it by at least 1.

For recursion, one must identify base cases and prove each call gets closer to a base case. If the problem size does not decrease or the stopping condition cannot be reached, the program may recurse infinitely or overflow the stack.

## 4. Same algorithm, multiple implementations

An implementation choice can change time constants, memory amount, safety, and hardware utilization. One needs to evaluate that choice in the context of actual data and operations.

### 4.1. Arrays and linked lists

An array stores elements contiguously in a memory region under the usual model. Accessing an element by index can be performed in constant time. A linked list stores separate nodes, each containing data and a link to the next or neighboring node.

| Criterion | Array | Singly linked list |
|---|---|---|
| Access `i`-th element | \(O(1)\) by index | \(O(n)\) if traversing from the head of the list |
| Sequential traversal | Sequential through contiguous memory | Following links between nodes |
| Insert at head of list | May require shifting elements | \(O(1)\) if head pointer is already held |
| Auxiliary memory for structure | Usually small per element | Needs to store extra links and node metadata |
| Memory locality | Usually good when traversing contiguously | Can be poorer due to scattered nodes |

The complexity levels in the table describe operation counts as a function of data size and do not fully reflect memory access latency. In practice, a sequential array scan typically utilizes CPU cache better than traversing a linked list with the same number of nodes, though exact results depend on allocation and platform.

### 4.2. Data structures affect algorithm cost

Suppose we need to check whether a value lies in a dataset:

- With an unsorted array, linear search needs at most \(n\) checks.
- With a sorted array, binary search needs \(O(\log n)\) comparisons, yet maintaining an ordered array under updates can be costly.
- With a hash table, lookup usually takes \(O(1)\) expected time under suitable hash function and collision-handling conditions; the worst case can still grow to \(O(n)\).

One cannot look only at the speed of a single isolated operation. One must account for the cost of building the structure, updates, storage, and how many times each operation is called across the entire program.

## 5. Cost models in analysis

Computers execute many kinds of operations, yet algorithm analysis needs a model simple enough for reasoning and comparison.

### 5.1. The simple RAM model

The RAM (Random Access Machine) model usually assumes that basic operations on one machine word and accessing one memory cell have constant cost. From that assumption, we count basic operations as a function of input size.

For example, given an array of `n` integers, the following loop performs one addition per element:

```text
sum = 0
for i = 0 to n - 1:
    sum = sum + A[i]
return sum
```

There are `n` element reads and `n` sum updates. If each operation is treated as constant cost, the running time has the form \(T(n)=c_1n+c_2\), with constants depending on the model and counting convention. Thus \(T(n)=\Theta(n)\).

This model is useful for comparing growth trends, yet the constant-cost assumption does not hold for every operation on real hardware. Fixed-length integer multiplication is usually treated as constant in the word-RAM model; operations on arbitrary-bit integers can take longer as the bit count increases. Accessing RAM, cache, and storage devices also have different latencies.

### 5.2. Input size must be defined

Not every problem has a single parameter `n`. One must choose size parameters suited to the data structure:

| Problem type | Common size parameters |
|---|---|
| Array or string | Number of elements or characters `n` |
| Matrix | Number of rows `r`, columns `c`, or total `r × c` |
| Graph | Number of vertices `V` and edges `E` |
| Large integer | Number of representation bits `b` |
| Database | Number of records, fields, data size, and index size |

For example, an algorithm traversing a graph's adjacency list typically has cost \(O(V+E)\), since it processes vertices and edges. Using only `V` can hide the case where a graph has many more edges than vertices.

### 5.3. Time and memory

Time complexity describes the number of operations or computational cost as a function of input size. Space complexity describes the amount of memory needed as a function of input size.

When discussing memory, distinguish between:

- **Input memory:** the space storing data supplied to the algorithm.
- **Auxiliary memory:** extra space used by the algorithm for processing, such as temporary arrays, visited arrays, or index structures.
- **Stack memory:** space storing function call state, local variables, and backtracking info; deep recursion can increase this part.
- **Total process memory:** also includes program code, libraries, heap, stack, buffers, and data managed by the runtime environment.

In many analyses, “auxiliary space complexity” excludes the space storing the input. When reporting, state clearly which convention is used. For instance, an in-place sorting algorithm may use \(O(1)\) auxiliary memory while still needing \(O(n)\) memory to store the input array.

## 6. From model to asymptotic complexity

After choosing a cost model and identifying input size, we build a function describing the required amount of resources. Asymptotic notation helps focus on trends when the input is large.

- \(O(g(n))\) is an asymptotic upper bound: beyond a sufficiently large size, the cost function grows no faster than a constant multiple of \(g(n)\).
- \(\Omega(g(n))\) is an asymptotic lower bound: the cost function is at least a constant multiple of \(g(n)\) when the input is sufficiently large.
- \(\Theta(g(n))\) is a tight bound: the function has both an upper bound and a lower bound of the same order \(g(n)\).

For example, linear search in an unsorted array has best-case time \(\Theta(1)\) if the target element is at the first position; worst-case time \(\Theta(n)\) if the element is at the end or absent. When considering the average case, one must state assumptions on position probability and input distribution.

Asymptotic notation drops constant factors and lower-order terms to express growth trends. If \(T(n)=4n^2+3n+8\), then \(T(n)=\Theta(n^2)\). That does not mean constants are erased from execution time; they merely do not determine the growth order when `n` is sufficiently large.

## 7. Why running time on real hardware can differ from the model

A simple model helps compare algorithms, whereas a real program is affected by many system layers.

### 7.1. Processor and degree of parallelism

The CPU executes instructions, handles branches, and can perform multiple tasks simultaneously across different cores or execution units. Compilers can optimize code, yet optimization ability depends on program structure and language semantics. Two programs with the same asymptotic operation count can still have different times due to machine instruction count, vectorization capability, branch prediction, and degree of parallelism.

One cannot assume that increasing core count will speed up a program proportionally. The work must have parts executable concurrently, and the costs of splitting work and synchronization must be counted; the sequential part still limits speedup.

### 7.2. Memory hierarchy

The CPU typically accesses data through multiple levels: registers, cache, RAM, and storage devices. These levels have different capacities and latencies. When data is accessed in contiguous regions and repeatedly, cache can hold nearby data to reduce wait time. When accessing randomly over a large data region, the program may frequently need to fetch data from slower memory levels.

Hence, two implementations with the same \(\Theta(n)\) complexity can differ markedly in time. For example, traversing a matrix in row order under row-major storage typically exploits memory contiguity better than traversing by column. Both may still perform `r × c` element accesses, yet the actual cost of accesses is not necessarily the same.

### 7.3. Operating system and I/O

A program may have to wait to read files, receive data over the network, write results, or wait for system resources. In these cases, total time is not just CPU computation time. Reading byte by byte or record by record with many system calls can cost more than reading in large blocks, even if the total data volume is the same.

When analyzing an application with many I/O operations, identify whether the primary resource is CPU, RAM, storage capacity, or bandwidth. An algorithm optimizing CPU operation count may not yield significant improvement if the program is bottlenecked by data reading speed.

### 7.4. Number representation and machine limits

A fixed-length integer can only represent a finite range of values. If a calculation exceeds this range, the language may specify overflow behavior, raise an error, or exhibit type- and platform-dependent behavior. Floating-point numbers have finite precision and can incur rounding errors.

When designing algorithms, check limits on intermediate values, data types, and representations. For instance, the product of two integers can exceed the original type's range even though each individual number is valid. The mathematical correctness of a formula does not automatically guarantee that its machine implementation produces exact results.

## 8. Example: linear search from specification to measurement

Consider the problem of finding the first position of value `x` in an array `A` of `n` elements. If no matching element exists, return `-1`.

### 8.1. Specification and algorithm

- Input: array `A` and value `x`.
- Output: smallest index `i` such that `A[i] = x`, or `-1` if no such index exists.
- Precondition: `A` is an array traversable from index `0` to `n - 1`.

Pseudocode:

```text
LINEAR-SEARCH(A, x):
    for i = 0 to length(A) - 1:
        if A[i] == x:
            return i
    return -1
```

### 8.2. Correctness argument

At the start of each iteration at index `i`, every position smaller than `i` has been checked and does not contain `x`. If `A[i] = x`, returning `i` is correct and is the first position containing `x`. If the loop finishes, all elements have been checked and none equals `x`, so returning `-1` is correct.

The loop increases `i` by 1 after each check and is bounded by `n`, so it terminates after finitely many iterations.

### 8.3. Resource analysis

In the best case, the first element equals `x`, needing only one comparison: \(T(n)=\Theta(1)\). In the worst case, the algorithm checks all `n` elements: \(T(n)=\Theta(n)\). If no auxiliary data structure of size depending on `n` is created, auxiliary memory is \(\Theta(1)\).

### 8.4. Impact of the runtime environment

If the array sits contiguously in RAM and is traversed sequentially, the processor can usually take advantage of prefetching and cache. If data is read from a file, file-reading cost may dominate most of the time. If the element appears very close to the start of the array in most runs, the observed average time can be much lower than when every run must scan almost the whole array.

Therefore, when measuring, record the array size, position or occurrence rate of the target value, data generation method, and storage source. Reporting only a single time number without describing the input makes it hard to explain or reproduce.

## 9. Measuring program performance meaningfully

Empirical measurement supplements theoretical analysis. Measurement results are only comparable when methodology and environment are sufficiently well controlled.

### 9.1. Designing the measurement

1. **Identify the quantity to measure:** CPU time, wall-clock time, peak memory, read/write count, or throughput.
2. **Choose representative data:** include multiple sizes, common cases, and boundary cases.
3. **Fix the environment:** record hardware, operating system, compiler or runtime version, and important flags.
4. **Separate preparation from measurement:** if the goal is to measure the algorithm, avoid including unrelated data generation or startup time; if the goal is to measure the whole application, state clearly which parts are included.
5. **Run repeatedly:** use multiple measurements, check for outliers, and report suitable statistics such as median or percentiles.
6. **Increase input size:** observe the growth trend instead of concluding from a single size.

### 9.2. Sources of noise

Results can vary due to background processes, CPU temperature and frequency, cache state, compiler optimizations, garbage collection, memory allocation, input data, and system load. A measurement that is too short is easily dominated by startup overhead and clock resolution.

For fair comparison, implementations must solve the same specification and receive the same data. Check output results to ensure the faster version is not faster because it skipped part of the work. When reporting, describe the measurement method and test conditions clearly enough for others to understand the results.

### 9.3. Combining analysis and experiments

Asymptotic analysis predicts trends when inputs are large and helps assess scalability. Empirical measurement shows performance on a specific environment and dataset. The two approaches complement each other:

- If analysis shows \(\Theta(n^2)\) yet measurements on small data are still fast, it may be due to a low constant or insufficiently large size.
- If an algorithm has a better order yet runs slowly on current data, the cause may be structure initialization cost, memory access, or a large constant.
- If time grows faster than expected, re-check the input model, nested operations, allocations, I/O, and data cases.

One should not replace analysis with a table of running times, nor use asymptotic notation to claim an exact number of milliseconds on a specific machine.

## 10. Common mistakes

- **Equating algorithms with source code:** an algorithm is a method; source code is one way of expressing and implementing that method.
- **Assuming short code always runs fast:** line count does not directly reflect operation count or execution cost.
- **Considering only the best case:** an application may frequently encounter average or worst cases; choose the case matching the requirements.
- **Ignoring data structures:** the same idea with different storage structures can change the complexity of key operations.
- **Treating every memory access as equal:** simple models are useful for analysis, yet cache and storage devices create real differences.
- **Measuring only once:** a single result can be noisy and unrepresentative of the trend.
- **Comparing non-equivalent programs:** two versions must solve the same problem, handle the same cases, and produce results with the same meaning.
- **Ignoring representation limits:** overflow, floating-point error, or running out of memory can make an implementation wrong even if the abstract algorithm is right.

## 11. Process for evaluating a solution

When evaluating an algorithmic solution, you can use the following checklist:

| Question | What to confirm |
|---|---|
| Is the problem clearly described? | Inputs, outputs, valid domain, and boundary cases |
| Is the algorithm correct? | Correctness and termination arguments |
| What is the input size? | Parameters suited to arrays, graphs, strings, or large numbers |
| Which cost model is used? | Basic operations, machine words, memory, or I/O |
| How does time grow? | Best, worst, or average case with clear assumptions |
| How much memory is needed? | Auxiliary memory, stack, and data structures |
| Does the implementation preserve the algorithm? | Data types, storage structures, and boundary-case handling |
| How is it measured on hardware? | Environment, data, run count, and measured metric |
| Are results reproducible? | Configuration and method described clearly enough |

This process connects correctness, asymptotic analysis, implementation, and measurement. A good solution must meet the specification first, and only then be evaluated for resources and performance in the usage environment.

## 12. Self-check

1. Explain the difference between an algorithm, an implementation, and a program running on hardware.
2. Why must the condition “the array is sorted” be stated in the specification when using binary search?
3. Does an algorithm taking \(\Theta(n)\) time necessarily run faster than every \(\Theta(n\log n)\) algorithm on all input sizes? Explain.
4. Why can traversing a contiguous array and traversing a linked list have different real-world times even though both traverse `n` elements?
5. Distinguish input memory, auxiliary memory, and total process memory.
6. When measuring two implementations, which factors need to be controlled so the comparison is meaningful?

**Suggested answers:**

1. An algorithm is an abstract solution method; an implementation maps the method into a language and data structures; a running program is the execution of an implementation on specific data and a specific environment.
2. Binary search relies on order to discard half of the search space at each step. If the sequence is not sorted, the elimination conclusion can be wrong.
3. Not necessarily. Asymptotic notation describes trends when inputs are sufficiently large; constants, initialization costs, and machine characteristics can make results on small sizes differ from intuition.
4. Arrays are usually stored contiguously and utilize cache well; list nodes can be scattered and require extra operations to follow links.
5. Input memory holds original data; auxiliary memory is the extra part for processing; total process memory also includes code, libraries, heap, stack, buffers, and regions managed by the runtime.
6. One needs to use the same specification and data, fix the environment and important flags, define what is counted in time, run repeatedly, and verify output results.
