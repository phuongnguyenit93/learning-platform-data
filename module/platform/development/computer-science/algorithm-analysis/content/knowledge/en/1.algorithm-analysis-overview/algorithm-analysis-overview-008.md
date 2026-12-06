# Role of assumptions, proofs, and empirical measurement

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we evaluate algorithms through correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, difficulty, parallel algorithms, I/O cost, and empirical measurement to understand how a solution scales as input size grows.

This lesson belongs to the **Overview** chapter and focuses on three complementary activities: stating assumptions clearly, proving what the algorithm guarantees, and measuring how the program actually runs. Each activity answers a different kind of question. Assumptions define the scope within which a conclusion is valid. Proofs establish correctness or an analytical bound within that scope. Empirical measurement provides evidence on the behavior of an implementation on specific hardware and data.

A reliable analysis conclusion must state clearly which problem it examines, which model it rests on, what it proves, and how it is empirically tested.

## 1. Why must assumptions be stated?

No algorithm analysis result is completely independent of a model. The same piece of code can have very different costs depending on data representation, operations treated as basic, input types, and runtime environment.

Assumptions turn a broad question like “is this algorithm fast?” into a testable statement:

- What form do valid inputs take?
- What quantity measures input size?
- Are we analyzing the best, worst, average, or expected case?
- Which operations are treated as constant cost?
- Do we care about time, memory, data accesses, operation counts, or parallel completion time?
- Does the conclusion apply to all valid inputs or only to a certain input distribution?

Without stating these things, two people may give two different results while each is answering a different question.

### 1.1. Assumptions about the input domain

First, describe the data the algorithm is allowed to receive. For example:

- Can the array be empty or does it always have at least one element?
- Can elements repeat?
- Is the array already sorted or not?
- Is the graph directed or undirected, and can it have negative weights?
- Are integers bounded in a machine type or can they be arbitrarily long?
- Does the data reside entirely in main memory or must it be read from disk?

A binary search algorithm guarantees correct results only when the input sequence is sorted in the same order the algorithm uses. If this condition is omitted, the correctness conclusion is no longer guaranteed.

Input assumptions also affect time. For linear search, the target element at the first position yields the best case; the element at the end or absent yields the worst case. If one measures only arrays where the element is always at the start, the result does not represent the cost of the remaining cases.

### 1.2. Assumptions about the size measure

We usually denote input size as n, yet n must have a concrete meaning.

- For arrays, n can be the number of elements.
- For strings, n can be the number of characters or bytes.
- For graphs, one may need to keep both vertex count V and edge count E.
- For large integers, the number of representation bits may be more appropriate than the numerical value.
- For externally stored data, the number of I/O blocks may matter more than the number of records.

A graph algorithm taking O(V + E) time cannot be fairly compared to another algorithm via a single variable n without explaining whether n represents V, E, or a specific relationship between them.

Input size also does not necessarily reflect the difficulty of every instance. Two arrays with the same n can differ in ordering, number of duplicate elements, or closeness to sorted order. Therefore, when a data trait affects the execution path, record that trait alongside n.

### 1.3. Assumptions about the cost model

Asymptotic analysis usually uses an abstract model to count operations. In the common RAM model, we assume certain basic operations on machine words have constant cost, such as reading an array cell, comparing two word-sized numbers, or performing addition on a fixed numeric type.

This assumption is useful for comparing algorithmic structure, yet it is not a complete description of all hardware:

- Multiplication, division, memory access, and control branches can have different latencies.
- Sequential memory access usually utilizes cache better than random access.
- An operation on an arbitrary-precision integer can take much time as bit count grows.
- Reading data from SSD, network, or disk has a totally different cost from reading RAM.
- Memory allocation, object copying, and garbage collection can affect real-world time.

Hence, when analyzing arithmetic operations on large integers, do not assume every operation is O(1). When analyzing out-of-core algorithms, model the number of block reads/writes. When analyzing parallel algorithms, consider processor count, communication cost, and non-parallelizable work.

### 1.4. Assumptions about the type of result

A time statement must specify the analysis type:

| Analysis type | Question |
|---|---|
| Best case | Among inputs of size n, how much does the most favorable case cost? |
| Worst case | Is there an input causing maximum cost, and what is the upper bound? |
| Average case | What is the average cost over a specified input set or distribution? |
| Expected | Over the algorithm's or data's random choices, what is the expected cost? |
| Amortized | How is the total cost of a sequence of operations bounded, even if an individual operation can be expensive? |

“Average” does not mean taking a few runs and dividing by the measurement count. Average-case analysis needs a defined distribution model on inputs or states. “Expected” must also indicate whether randomness lies in the data or in the algorithm.

## 2. What questions do proofs answer?

A correctness proof establishes that the algorithm meets the stated specification for every input in the assumed domain. A complexity proof establishes a bound on required resources in the chosen model. These two tasks are related yet do not replace each other.

A program can be very fast yet return wrong results. An algorithm proved correct can still be too slow or exceed memory limits for the input sizes that need to be processed.

### 2.1. Specification before proof

A specification usually states:

- **Precondition:** what must be true before the algorithm runs.
- **Postcondition:** what must be true when the algorithm finishes.
- **Termination condition:** why the algorithm does not run forever.

For example, a binary search specification can be:

- Precondition: array A is sorted in non-decreasing order.
- Input: array A and value x.
- Postcondition: if x appears, return an index i such that A[i] = x; if it does not appear, return a not-found indicator.

The postcondition does not necessarily require returning the first occurrence position if the specification does not say so. The proof must match exactly what is required, without adding or dropping conditions on its own.

### 2.2. Proving a loop with an invariant

A common technique is the loop invariant. An invariant is a predicate that must be true at defined points in a loop. To prove it, three steps are usually needed:

1. **Initialization:** prove the invariant holds before the first iteration.
2. **Maintenance:** assume the invariant holds at the start of an iteration; prove it still holds at the start of the next iteration if the loop continues.
3. **Termination:** combine the invariant with the stopping condition to deduce the postcondition.

For example, linear search in an array:

~~~text
LINEAR-SEARCH(A, n, x):
    i = 0
    while i < n:
        if A[i] == x:
            return i
        i = i + 1
    return NOT_FOUND
~~~

We choose the invariant: at the start of each iteration, every element in the range from 0 to i - 1 differs from x.

- Initially i = 0, the examined range is empty so the invariant holds.
- If A[i] differs from x, after incrementing i by 1, every element from 0 to the new i - 1 differs from x; the invariant is maintained.
- If the algorithm returns i, the comparison right before confirms A[i] = x.
- If the loop finishes because i = n, the invariant tells us every element in the array differs from x, so NOT_FOUND is the right result.

This argument proves correctness for an array of n elements, including when n = 0.

### 2.3. Proving recursion and termination

For recursive algorithms, two things usually must be proved:

- Base cases return the right result.
- If subcalls return right results per their specifications, the combining step produces the right result for the current problem.

Additionally, one must prove calls eventually reach base cases. One can use a non-negative decreasing quantity, such as remaining element count. If this quantity strictly decreases along every branch and cannot decrease infinitely, recursion will terminate.

A step-by-step partial correctness proof without proving termination is still insufficient for total correctness. The program might fail to return a result on some input.

### 2.4. Proving time and memory bounds

Once we have a cost model, we prove bounds by counting operations or solving recurrence relations.

For example, linear search performs at most n comparisons between A[i] and x. Thus the comparison count belongs to O(n). With an input where x does not appear, the algorithm performs all n comparisons; hence the worst-case lower bound is Ω(n). Combining both sides, worst-case time is Θ(n).

A bound must be tied to a quantity and a case type. The sentence “the algorithm runs in O(n)” is only meaningful when we know what n measures, which resource is counted, and which input set the bound applies to.

Similarly, memory must be analyzed separately. Linear search in the form above uses only a few auxiliary variables and therefore has O(1) auxiliary memory, excluding the input array. If counting the input too, total memory must be expressed under a clear convention.

## 3. Why is empirical measurement still needed?

Mathematical analysis describes behavior under a model. Empirical measurement shows how a concrete implementation runs on a concrete system.

Empirical measurement helps answer questions that asymptotic notation does not answer on its own:

- How much do actual running times differ between two algorithms both in O(n log n)?
- Are hidden constants and allocation overheads large?
- When data exceeds cache size, how does performance change?
- Does an implementation utilize multiple CPU cores?
- Does reading data from disk overshadow computation time?
- Does an optimization improve real workloads or only one test dataset?

Measurement results are always tied to the hardware, OS, compiler, configuration, program version, and data used. Thus, measurements are scoped evidence, not laws applying to every machine and every input.

## 4. Designing a meaningful measurement

A good measurement begins with a specific question and a testable hypothesis. For example:

> Hypothesis: when array size doubles, the time of a full array scan roughly doubles, provided per-element cost stays nearly stable and data remains in the same memory access regime.

This hypothesis states both a prediction and conditions. If data exceeds cache or begins paging, the measured ratio may differ.

### 4.1. Choosing representative workloads

A workload is a set of data and operations used to evaluate a program. It should reflect meaningful cases for the application:

- Small, medium, and large sizes.
- Random, sorted, reversed, or heavily duplicated data if those characteristics affect the algorithm.
- Favorable and unfavorable cases.
- In-RAM data and I/O-bound data, if both fall within the usage scope.
- Query, update, and read/write ratios matching realistic loads, if measuring an online processing system.

One should not choose only data favoring the algorithm. If an application receives data from multiple sources, describe the data groups and their proportions.

### 4.2. Fixing comparison factors

When comparing two implementations, keep conditions as identical as possible:

- Same input data and same output requirements.
- Same result verification rules.
- Same machine, OS, configuration, and power/resource mode.
- Record compiler version, optimization flags, and libraries.
- Separate data preparation time from algorithm time if the question targets only the algorithm.
- If data preparation is part of the real application, measure end-to-end time as well.

One must never compare an optimized compiled build against a debug-mode build and conclude the difference comes from the algorithm.

### 4.3. Repeated measurements and reporting variability

Running time can fluctuate due to CPU scheduling, background tasks, cache, filesystem, and other factors. One measurement is not enough to describe stability.

A practical procedure usually includes:

1. Dry runs to validate data and warm up the environment if the system has a JIT or initialization mechanism.
2. Performing multiple independent measurements on the same workload.
3. Recording every individual result, not just saving one aggregated number.
4. Reporting median or mean with appropriate dispersion; state the aggregation method clearly.
5. If outliers occur, investigate the cause instead of silently deleting unfavorable measurements.

The median is less skewed by occasional spike runs. The mean is useful when estimating expectation, yet should be accompanied by standard deviation, confidence intervals, or percentiles when appropriate. For services, percentiles such as p95 and p99 can matter more than the mean because they reflect the experience of slow requests.

### 4.4. Avoiding common measurement errors

- **Measuring out-of-scope initialization:** if the goal is measuring the processing loop, generating data inside the timed region can distort the answer.
- **Not checking results:** the compiler may eliminate work producing no observable result; the program runs faster yet no longer performs the intended computation.
- **Data too small:** measured time is dominated by function calls, timer overhead, and startup.
- **Running only once:** system noise can reverse conclusions.
- **Changing multiple factors at once:** impossible to tell which factor caused the difference.
- **Measuring only time:** an algorithm might be faster yet use much more memory or I/O.
- **Ignoring correctness:** a fast yet wrong result is not a valid improvement.

Measurement tools also have their own resolution and overhead. Use a monotonic clock with adequate resolution, measure long enough to reduce timing error, and avoid letting instrumentation code significantly alter the execution path being evaluated.

## 5. Comparing theory with experiments

Analysis and measurement should be viewed as two perspectives on the same question.

| Theoretical analysis | Empirical measurement |
|---|---|
| Considers all inputs in a model or defined input class | Considers only the workloads executed |
| Separates growth order from constants in asymptotic notation | Reflects both constants and implementation overheads |
| Can prove bounds when arguments are complete | Provides observational evidence, does not prove for all inputs |
| Based on cost model and assumptions | Based on hardware, software, configuration, and measurement method |
| Helps predict as n grows | Checks predictions within the measured data range |

If measured results differ from predictions, do not immediately conclude the analysis is wrong. Check in turn:

1. **Does the model match the implementation?** Are there copying, allocation, validation, or data conversion operations not yet counted?
2. **Does the workload match assumptions?** Does the data have a different distribution, many duplicates, or unexpected sizes?
3. **Which resource is limiting?** CPU, memory, cache, I/O, network, or synchronization?
4. **Is data size large enough?** At small sizes, constants can overshadow growth order.
5. **Is the measurement reliable?** Are there background tasks, thermal throttling, timer error, or an unsuitable timed region?

A discrepancy may indicate that assumptions do not describe the system accurately, or that the implementation has an unmodeled bottleneck.

## 6. Running example: linear search and binary search

Suppose we need to check whether a value x appears in an array A of n elements.

### 6.1. Two algorithms and applicability conditions

Linear search:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

This algorithm does not require the array to be sorted. It checks each element in turn.

Binary search:

~~~text
BINARY-SEARCH(A, left, right, x):
    while left <= right:
        mid = floor((left + right) / 2)
        if A[mid] == x:
            return mid
        if A[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return NOT_FOUND
~~~

This algorithm requires the array to be sorted in non-decreasing order. Each iteration discards roughly half the remaining segment.

### 6.2. Analysis results

For linear search:

- Best case: Θ(1), if the element is at the first position.
- Worst case: Θ(n), if the element is at the end or absent.
- Auxiliary memory: O(1).

For binary search:

- Best case: Θ(1), if the element is right at the middle position on the first step.
- Worst case: Θ(log n), because each iteration reduces segment size by about half.
- Auxiliary memory: O(1) for the iterative version above.

These results only compare the cost of the search operation. If the array is initially unsorted, sorting cost and expected query count must be included.

### 6.3. Incorporating preprocessing cost into decisions

Suppose we need to execute q queries on the same unsorted array. Two options can be compared:

- Linear search for each query: worst-case total cost proportional to qn.
- Sort once then binary search: sorting cost is typically Θ(n log n), after which q queries cost Θ(q log n).

Simple model for the two options:

~~~text
T_linear(n, q) = Θ(qn)

T_sort_and_search(n, q) = Θ(n log n + q log n)
~~~

When q is small, sorting cost may not pay off. When q is large, preprocessing can be offset by faster queries. The actual crossover point also depends on constants, sorting method, query distribution, and memory access costs.

A meaningful measurement should run both options on the same datasets, varying n and q, while verifying that both options return equivalent results. One should not measure only the binary search loop while omitting sorting time if the application must perform that step.

### 6.4. Sample result table template

When benchmarking, you can keep the following table and fill in measured numbers:

| Size n | Query count q | Linear time | Sort + binary time | Auxiliary memory | Workload notes |
|---:|---:|---:|---:|---:|---|
| 1.000 | 1 | Not measured | Not measured | Not measured | Test data |
| 10.000 | 10 | Not measured | Not measured | Not measured | Test data |
| 100.000 | 100 | Not measured | Not measured | Not measured | Test data |
| 1.000.000 | 1.000 | Not measured | Not measured | Not measured | Test data |

The “Not measured” cells serve as a reminder that this is a planning template, not empirical results. One must never fill in estimated numbers and present them as executed results.

## 7. Assumptions and measurements in advanced models

When moving from simple sequential algorithms to larger systems, both assumptions and measurement methods must be extended.

### 7.1. Randomized algorithms and probabilistic analysis

For randomized algorithms, one run can take a different path from another even on the same input. We must distinguish:

- Expected time over the algorithm's random choices.
- Average time over an input distribution.
- Probabilistic bounds, such as the probability that cost exceeds a threshold.

When measuring, record the seed or random number generator, run count, and input distribution. A few lucky runs are not enough to prove an expected bound.

### 7.2. Amortized analysis

A single operation can be expensive, yet a long sequence of operations has low average cost. For example, appending to a dynamic array usually costs O(1) amortized if capacity grows geometrically, even though an expansion must allocate and copy Θ(n) elements.

Measuring a single expansion operation cannot represent amortized cost. Measure a sufficiently long sequence, compute total time or total operations, and divide by operation count to observe average cost across the sequence.

### 7.3. Parallel algorithms

Sequential time does not directly tell running time on multiple processors. Distinguish:

- Work W: total number of operations or total amount of work.
- Depth D: length of the longest dependency path in the computation.
- Running time on P processors, which can be affected by synchronization and communication.

Speedup is usually calculated as sequential time divided by parallel time on the same problem. Parallel efficiency also considers speedup divided by processor count. When measuring, report core count, thread configuration, data size, launch overhead, and synchronization. One should not infer scalability from a single measurement at one core count.

### 7.4. I/O cost and big data

If data does not fit entirely in RAM, block read/write counts can dominate total time. A model counting only comparisons can underestimate the cost of an algorithm accessing data randomly.

For out-of-core problems, state block size, RAM capacity, read/write counts, and access patterns. Measurements should record both I/O time and CPU time if possible. Results depend on storage devices and buffer cache state, so describe how data and cache state are prepared.

## 8. From analytical conclusions to engineering decisions

An algorithm evaluation report should help readers make decisions. To do so, link every conclusion to its evidence and limitations.

A concise yet informative report structure can include:

1. **Problem and specification:** inputs, outputs, validity conditions, and correctness requirements.
2. **Assumptions:** sizes, data distribution, cost model, resources, and analysis type.
3. **Correctness argument:** invariants, induction, recursive structure, or appropriate reasoning.
4. **Resource analysis:** time, memory, I/O, or parallel work.
5. **Experimental design:** workload, environment, repetition count, tools, and aggregation method.
6. **Results:** tables or plots with units, input sizes, and variability.
7. **Interpretation:** do results match predictions, where are the limits, and what needs checking next.

When choosing between two algorithms, weigh correctness, complexity, constants, memory, scalability, and usage conditions. An algorithm with a better growth order may not be the best choice for very small inputs or environments with large preprocessing costs. Conversely, a fast benchmark on small data does not guarantee the algorithm keeps its edge as n increases.

## 9. Misconceptions to avoid

**“Tested and right on many datasets, so the algorithm is proved correct.”** Testing checks only the cases executed. A proof requires reasoning covering every input within the specification's scope.

**“With a correctness proof, real-world performance is definitely good.”** A correctness proof does not establish speed. Resource analysis and measurement of the implementation are needed.

**“O(n) is always faster than O(n log n).”** At small sizes, constants and implementation overhead can dominate. Asymptotic notation describes trends when n is sufficiently large.

**“The average of a few benchmark runs is average-case analysis.”** Average-case analysis requires a defined input distribution. Benchmarks represent only the measured data and environment.

**“One measurement is enough to conclude.”** System noise can have a big effect. Repeat measurements and report variability.

**“Every operation costs O(1).”** This is an assumption of certain models, not true for all operations and data types. Big-integer operations, I/O, and communication may require separate models.

**“A faster benchmark means a better algorithm in all cases.”** Results can depend on the workload. Test across multiple sizes and meaningful input characteristics.

**“Preprocessing can be ignored.”** If the application must sort, index, or load data before querying, that cost belongs to the solution's total cost.

## 10. Process for evaluating an algorithm

The following process can be applied to a new problem:

1. Write the specification of inputs, outputs, and validity conditions.
2. Choose an appropriate size measure; keep multiple parameters if one variable does not sufficiently describe the data.
3. State the computation model and resources to evaluate.
4. Choose the analysis type: best, worst, average, expected, or amortized.
5. Prove the algorithm satisfies the specification and terminates.
6. Model time, memory, I/O, or parallel cost.
7. Build a workload representative of intended usage.
8. Measure repeatedly in a described environment and save raw data.
9. Compare predictions against observations; investigate discrepancies.
10. Write conclusions along with applicability scope and evidence limits.

### Self-check exercises

**Exercise 1.** A binary search algorithm receives an unsorted array. Point out which assumption is violated and why a benchmark might still return right results on a few runs.

**Exercise 2.** A program is tested on 20 inputs and returns correct results. What does that prove, and what does it not yet prove?

**Exercise 3.** Two algorithms have worst-case times Θ(n) and Θ(n log n) respectively. Name at least three factors that could make the second algorithm run faster on a small workload.

**Exercise 4.** You need to compare linear search with sorting once then binary searching on the same array. Identify the costs that must be included in the comparison when there are q queries.

**Exercise 5.** An append to a dynamic array occasionally has to copy all elements. Why does measuring only the single most expensive append not accurately describe amortized cost?

### Suggested answers

1. Binary search requires suitably ordered data. A few runs might still find the right element by chance, yet provide no guarantee for all inputs.
2. One can conclude the program produced right results on the 20 tested inputs, in the environment and configuration used. It has not yet proved correctness for the entire input domain, nor has it proved time or memory bounds.
3. Implementation constants, small size, cache utilization, allocation costs, favorable data, or different startup costs can change the outcome.
4. One must include the one-time sorting cost, q searches, auxiliary memory, how data is created and stored, and whether the array can be reused across queries.
5. Amortized analysis considers total cost across a sequence of operations. One expensive copy is spread across many low-cost appends; measuring only the most expensive operation reflects an isolated case.

## Conclusion

Assumptions define the scope and model upon which a conclusion rests. Proofs tell whether the algorithm meets the specification and stated resource bounds. Empirical measurement tells how an implementation behaves on concrete workloads and environments.

These three activities form a testable evaluation workflow: state conditions clearly, reason with evidence, measure under controlled conditions, and explain any differences. When conclusions always come with assumptions, models, bound types, and empirical scope, we have a firmer basis to choose algorithms suited to data scale and system requirements.
