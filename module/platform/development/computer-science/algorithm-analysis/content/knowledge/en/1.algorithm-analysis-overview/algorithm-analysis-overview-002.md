# Distinguishing correctness, solvability, and execution efficiency

When evaluating an algorithm, three questions often arise together but need to be answered separately: does the algorithm produce the correct result, can the problem be solved by a finite procedure, and does execution consume resources at an acceptable level? A program can run very fast yet answer wrongly. A problem may have a mathematical solution yet not necessarily have a general algorithm to find it. A correct algorithm that always terminates may still require too much time or memory to use with real-world data.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we learn how to analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. We also examine lower bounds, problem difficulty, parallel algorithms, I/O cost, and empirical measurement. Those tools serve the three foundational questions of this lesson: is it correct, is it solvable, and is it solved efficiently?

After this lesson, you can:

- Distinguish the correctness of an algorithm from whether an input instance has a solution.
- Explain solvability at the algorithmic level, including computability and decidability.
- Distinguish partial correctness, termination, and total correctness.
- Evaluate efficiency using time, memory, and resources appropriate to the execution model.
- Recognize why correctness, solvability, and efficiency are three independent yet related criteria.
- Apply these criteria to compare algorithms and choose an approach suited to the data scale.

## 1. Three distinct questions when evaluating an algorithm

Consider a simple requirement: find a value x in an array of integers.

We need to separate three questions:

1. **Correctness:** If the algorithm returns an index, is that index within the array and is the element there equal to x? If the algorithm reports not found, is x truly absent?
2. **Solvability:** Is there a finite procedure that can process every array in the specified input domain and output the required answer?
3. **Efficiency:** How many operations, how much memory, or how many read/write operations does that procedure require as the number of elements grows?

The three criteria do not replace one another:

- An algorithm can be very fast yet wrong. For example, checking only the first element and then concluding not found is fast, but does not solve the general search problem correctly.
- An algorithm can be right when it stops, yet fail to terminate on some inputs. In that case it does not meet the requirement of an algorithm solving the problem across the entire input domain.
- An algorithm can be correct and always terminate yet be too slow. For example, trying every permutation to sort an array can produce the right result, but the number of cases grows factorially and quickly exceeds execution capacity.
- A problem may have an answer for each specific instance, yet a general algorithm that always determines the answer for all inputs may not exist.

When reading an algorithm description, identify clearly which criterion is being discussed. The word “solvable” sometimes refers to the existence of an answer for an instance, and sometimes refers to the existence of a general algorithm. These two usages must be distinguished.

## 2. Correctness: does the result satisfy the specification?

Correctness describes the relationship between the input, the algorithm's behavior, and the required output. We cannot conclude an algorithm is correct merely because the program runs without errors or produces a plausible-looking value. The result must satisfy the specification across the entire committed input domain.

### 2.1. Modeling the correctness requirement

Let D be the valid input domain. For each input x in D, let R(x, y) be the predicate stating whether output y meets the problem's requirement for x.

An algorithm A is totally correct when:

- A terminates for every x in D.
- The result y returned by A satisfies R(x, y).

If the problem has a unique result, R can describe y by a function value f(x). If multiple valid results exist, R allows multiple different values of y. For instance, a problem asking to find a path from s to t may accept any valid path; the shortest-path problem additionally requires the path length to be minimal.

This is very important when checking correctness. Two implementations should not be required to return the exact same output sequence if the specification permits multiple answers. One must check the property that every valid answer must satisfy.

### 2.2. Preconditions, postconditions, and Hoare triples

A precondition describes the assumption that must hold before the algorithm runs. A postcondition describes what must hold when the algorithm finishes.

The contract can be expressed using a Hoare triple:

    {P} A {Q}

Where P is the precondition, A is the algorithm, and Q is the postcondition. The meaning of the triple is: if P holds before executing A and A terminates, then Q must hold after execution.

For example, with binary search:

- P: array A is sorted in non-decreasing order and indices are 0-based.
- Additional input: target value x.
- Q: if it returns k not equal to -1, then 0 ≤ k < n and A[k] = x; if it returns -1, then there is no index i in the array satisfying A[i] = x.

If the specification requires returning the first occurrence index, Q must add the condition that every element before k differs from x. Requiring only A[k] = x is insufficient to prove the rule of choosing the first position.

A precondition is not a way to evade responsibility. It must be stated clearly so callers know what data to provide. If the array is not sorted yet the algorithm is still called, the binary search contract is no longer guaranteed.

### 2.3. Partial correctness and total correctness

**Partial correctness** states that if the algorithm terminates on an input satisfying the precondition, then the result satisfies the postcondition. It does not yet assert whether the algorithm terminates.

**Termination** states that the algorithm completes after a finite number of steps on the input under consideration. To prove an algorithm solves the problem across the entire domain D, we need to prove it terminates for every input in D.

**Total correctness** combines partial correctness with termination on all valid inputs.

For example, consider the following loop to count from 1 to n:

    i = 1
    count = 0
    while i <= n:
        count = count + 1
        i = i + 1
    return count

With the precondition that n is a non-negative integer, the loop terminates because i increases by 1 after each iteration and eventually becomes greater than n. Upon termination, count equals n. We need both arguments: the loop produces the right result and the loop actually stops.

Conversely, the following program does not terminate when n is greater than 0:

    i = 1
    while i <= n:
        i = i - 1

The condition expression remains true after every iteration because i decreases. The program can execute infinitely many steps. Even though it does not return a wrong result, it also does not complete the task.

### 2.4. Proofs, testing, and coverage

A correctness proof uses mathematical reasoning to confirm that the algorithm satisfies the specification for every input in the defined domain. Testing runs the program on a finite set of cases to detect bugs in the implementation or in the assumptions.

Testing is very useful, yet even a large number of test cases does not automatically prove a program is correct for all inputs. A bug might appear only at very large sizes, at a boundary value, or in a rare data structure.

For iterative algorithms, we often prove correctness using a **loop invariant**:

- Initialization: the invariant holds before the first iteration.
- Maintenance: if the invariant holds before an iteration and that iteration executes, the invariant still holds after the iteration.
- Termination: when the loop stops, the invariant combined with the stopping condition implies the required result.

For recursive algorithms, we often use induction on the problem size or data structure. Besides correctness, one must prove that the recursive parameter progresses toward a base case to guarantee termination.

## 3. Solvability: does a general algorithm exist?

The phrase “a solvable problem” has at least two meanings. A specific input instance may or may not have an answer. At the level of computability theory, the other question is whether there exists a finite algorithm that can process every valid input and correctly determine the answer.

### 3.1. Having a solution for an instance

For example, the path-finding problem takes a graph G and two vertices s, t. There are two situations:

- There is a path connecting s and t.
- There is no path connecting s and t.

Both are valid inputs. A correct path-finding algorithm must return a path when one exists and report no path when none exists. The absence of a path does not mean the algorithm failed; that may itself be the right answer.

Similarly, an equation-solving problem may have one solution, multiple solutions, or no solution. The specification must state whether the algorithm needs to find one solution, list all solutions, or identify the unsolvable case.

### 3.2. Computable problems

A problem is considered **computable** if there exists an algorithm that performs the required task on every input in the specified domain, terminates, and gives the correct result.

For decision problems, the output is usually Yes/No. A problem is **decidable** if there exists an algorithm that always terminates and answers correctly for every valid input.

For example, checking whether an integer n is even is a decidable problem: check the remainder of n when divided by 2 and answer Yes or No. The procedure always terminates.

For function problems, the output can be a value computed from the input. For search problems, the output can be an object satisfying a condition or a notice that no such object exists. Regardless of the output format, the core requirement remains that the algorithm must fulfill the contract over the entire input domain.

### 3.3. Undecidable problems

Not every mathematical question or question about programs has a general algorithm that always terminates to answer it.

A classic example is the **halting problem**: given an arbitrary program and its input, decide whether that program terminates or runs forever. No general algorithm exists that can always terminate and answer this question accurately for every pair of program and input.

This result does not say we cannot determine whether a specific program halts. Many cases can be analyzed. What is impossible is building a single decider that is always right and always terminates for all arbitrary programs.

An algorithm might only recognize one side of the answer. For instance, simulating a program will tell us the program halts if we observe it halt; however, if the program runs forever, simulation never provides finite proof that it will not halt. This one-sided recognition differs from an algorithm that decides both Yes and No.

### 3.4. Solution existence, computability, and efficiency are three separate issues

Consider the problem of finding a subset whose sum equals a target T:

- A specific input may or may not have a matching subset.
- The general problem has an exact search algorithm; therefore it is computable.
- An approach that tries every subset may need about 2^n cases, so the cost grows very quickly when n is large.

This is an example showing that a problem can be computable yet a direct solution is inefficient for large inputs. Solvability does not equate to solvability within practical time.

## 4. Execution efficiency: how many resources are needed?

Efficiency evaluates the resources an algorithm consumes when processing inputs. The most common resources are time and memory, though depending on the environment there are also read/write counts, bandwidth, number of processors, energy, or communication cost.

### 4.1. Input size determines how we measure

Before writing complexity, we must define input size. Some examples:

- Array of n elements: size is usually n.
- Graph with V vertices and E edges: usually both V and E must be kept.
- Matrix with r rows and c columns: size can depend on r, c, or the product rc.
- Integer N: if N is stored in binary, the number of input bits is approximately log₂(N), not N.

The last point is especially important. An algorithm running in O(N) steps is linear in the numerical value N, yet if the input has only log₂(N) bits, that cost is exponential in the length of the input representation. Therefore, when evaluating algorithms on large numbers, one must state clearly whether size is measured by value or by number of bits.

### 4.2. Time and memory

**Time complexity** describes the growth rate of the number of operations or execution cost with respect to input size. **Space complexity** describes the amount of memory needed with respect to input size.

Some common growth classes:

| Class | General meaning | Typical example |
|---|---|---|
| O(1) | Does not grow with input size | Reading an element by index |
| O(log n) | Grows slowly when size multiplies | Binary search |
| O(n) | Grows proportionally to number of elements | Traversing an array |
| O(n log n) | Common in efficient comparison-based sorting algorithms | Merge sort |
| O(n²) | Grows quadratically with size | Two nested loops over n elements |
| O(2ⁿ) | Grows exponentially | Enumerating all subsets |
| O(n!) | Grows factorially | Enumerating all permutations |

Big-O notation describes an asymptotic upper bound, ignoring constants and lower-order terms. It does not directly tell how many milliseconds a program takes to run. Two algorithms both in O(n) can still have different real-world running times due to constants, memory access, data organization, and the runtime environment.

### 4.3. Best, average, and worst cases

An algorithm may incur different costs on inputs of the same size.

- **Best case:** the most favorable input under the model being considered.
- **Worst case:** the input causing the largest cost.
- **Average case:** the expected cost under a specified probability distribution.

For example, linear search in an array of n elements:

- If the target element is at the first position, only one comparison is needed.
- If the element is at the end or absent, n comparisons may be needed.
- If the occurrence position is uniformly distributed and the element is guaranteed to be present, the expected number of comparisons is (n + 1) / 2.

Thus, when saying linear search takes O(n) time, we are usually referring to the worst-case upper bound. If n is large, the worst case helps establish a guaranteed limit. If the actual input distribution is well known, average-case analysis can provide useful additional information.

### 4.4. Amortized analysis and expected time

A single operation can be expensive, yet a long sequence of operations can have a low average cost. **Amortized analysis** evaluates the total cost of a sequence of operations in the worst case, then distributes that cost across each operation.

For example, a dynamic array sometimes has to allocate a larger memory region and copy all elements when out of space. An append that triggers copying may take O(n), yet if capacity doubles on each expansion, the total number of elements copied over m appends is only O(m). Hence the amortized cost per append is O(1).

Amortized cost must be distinguished from probabilistic average cost. Amortization does not require assuming a random input distribution; it analyzes the total cost of any valid sequence of operations in the chosen model. Expected time uses probability to compute the average value of cost under a random model.

## 5. Comparing the three criteria through examples

### 5.1. Linear search and binary search

For an unsorted array, linear search checks elements one by one:

    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1

The algorithm is correct if it returns an index with A[i] = x when found and returns -1 when no matching element exists. It terminates after at most n checks. Worst-case time is O(n), and auxiliary memory is O(1).

Binary search halves the search region at each step and thus has O(log n) time. However, it requires the array to be sorted in the proper order. If this precondition fails, discarding half the array may eliminate the position containing x.

Both algorithms can be correct and both terminate on their respective input domains. The difference in efficiency is that binary search is faster when the array is already sorted. If the array must be sorted from scratch for each query, the preparation cost is typically O(n log n), so this cost must be included in the comparison. If an array is sorted once and receives many queries, the preparation cost can be shared across queries.

### 5.2. A correct algorithm that is too slow

To find a subset summing to T, we can enumerate all 2^n subsets and check each subset's sum. If implemented correctly, the algorithm answers accurately and always terminates for finite n.

However, when n increases by one, the number of subsets doubles. When n is sufficiently large, this approach is no longer viable within typical time limits.

This example shows that “having an algorithm” is not enough to conclude a solution is useful. We must evaluate input scale, resource limits, and time requirements. For high-difficulty problems, one may need approximation algorithms, heuristics, parameterization, or accepting limits on input size.

### 5.3. A fast program that is wrong

Suppose a function checking whether an array is increasing only compares the first and last elements. It runs in O(1), yet the array [1, 5, 3, 8] will be wrongly concluded to be sorted in increasing order.

Speeding up a program does not make it correct. If an optimization changes the result on any valid input, it has altered the specified behavior and must be treated as a bug.

### 5.4. Correct on a narrow domain does not mean correct on a wide domain

An algorithm might be correct if n is always less than 100, yet fail when n is larger due to integer overflow or out-of-bounds indices. If the specification allows n up to one million, testing only small inputs does not prove correctness over that domain.

Conversely, if the input domain is clearly bounded, an algorithm can be valid within that scope. The domain of correctness is always tied to the preconditions and stated limits.

## 6. Solvability and computational difficulty

After knowing a problem is computable, we still need to ask how rapidly the cost to solve it grows. Computational complexity theory studies this question by classifying problems according to the resources required.

### 6.1. Polynomial time and exponential time

With n as the size of the input representation, a polynomial-time algorithm typically has the form O(n^k), where k is a constant. For example, O(n), O(n²), and O(n³) are all polynomial.

Exponential time can have the form O(2^n) or O(3^n). As n increases, the cost usually grows very fast. An O(2^n) algorithm may be usable for small inputs but becomes infeasible when n grows moderately.

This is an asymptotic classification, not a guarantee that every polynomial algorithm is fast in practice. O(n^100) is polynomial yet useless at large sizes; O(2^n) may still be suitable when n is very small. Constants, data structures, hardware, and time requirements all affect practical decisions.

### 6.2. P and NP at an overview level

For decision problems:

- **P** is the class of problems that can be solved by a deterministic algorithm in polynomial time with respect to input size.
- **NP** is the class of problems for which, if the answer is Yes, an appropriate witness or certificate can be verified in polynomial time.

Every problem in P is also in NP, because if we can find the answer quickly, we can also verify the answer quickly. Whether P equals NP remains a major open problem in computer science.

NP should not be understood as “unsolvable” or “having no algorithm”. An NP problem can still have an exact algorithm, only it is unknown whether a polynomial-time algorithm exists for all cases. Brute-force algorithms can still solve finite inputs, only the cost may grow too fast.

### 6.3. Lower bounds and optimality in a model

An upper bound describes at most how many resources a specific algorithm needs as a function of input size. A lower bound describes the minimum amount of resources that any algorithm in a given computation model must use for the problem.

For example, in the comparison model, sorting n distinct elements requires at least Ω(n log n) comparisons in the worst case. Merge sort takes O(n log n) time, so it reaches the same order as this lower bound and is asymptotically optimal in the comparison model.

Lower bounds are always tied to assumptions and models. If exploiting a small value domain, special operations, or additional input structure is allowed, an algorithm can bypass some limits of the comparison model. Therefore, when calling an algorithm optimal, one must state optimal by which criterion and in which model.

## 7. Efficiency across different execution models

CPU time and memory are not always the entirety of cost. An algorithm running on disk, across multiple machines, or on parallel processors can be limited by other resources.

### 7.1. I/O cost

For data larger than main memory, the time to read and write data blocks can dominate execution time. In that case, counting CPU operations does not fully reflect efficiency.

In the I/O model, we usually care about the number of block transfers between external memory and internal memory. An algorithm processing data sequentially can be more efficient than one making continuous random accesses, even if the number of computational operations is comparable.

When comparing, one must state clearly where the data resides, the block size, memory capacity, and how read/write costs are counted.

### 7.2. Parallel algorithms

A parallel algorithm uses multiple processors to perform work concurrently. Two useful concepts:

- **Work** is the total amount of computation if summing all operations across processors.
- **Span** is the length of the longest dependency path, i.e., the minimum ideal time when sufficiently many processors are available and certain coordination overheads are ignored.

Increasing the number of processors does not guarantee time decreases proportionally. Sequential dependencies, synchronization, memory contention, and communication can limit speedup. A parallel algorithm must also ensure correct results under every allowed execution schedule, avoiding race conditions and ordering bugs.

### 7.3. Empirical measurement

Asymptotic analysis helps predict trends as inputs grow, while empirical measurement shows behavior on specific hardware, data, and environments.

A meaningful measurement should:

- Use representative datasets and state clearly how the data is generated.
- Measure multiple input sizes to observe the trend.
- Separate initialization, data reading, preprocessing, and the algorithm portion when needed.
- Run repeatedly and report summary statistics such as the median or percentiles.
- Record hardware environment, compiler or runtime version, and relevant configurations.
- Check the output to ensure the measured version is still correct.
- Avoid general conclusions from a single run or a single dataset.

Empirical measurement does not replace correctness proofs or complexity analysis. It adds evidence on constants, cache effects, I/O, compiler optimizations, and environmental traits that theoretical models may simplify.

## 8. An ordered evaluation process

When choosing or evaluating an algorithm, one can follow this process:

1. **Write the specification.** Identify valid inputs, outputs, preconditions, postconditions, and how to handle cases with no answer.
2. **Determine solvability.** Clarify whether the problem has a solution for individual instances and whether a general algorithm that always terminates exists.
3. **Prove correctness.** Show why the algorithm returns results satisfying the specification and why it terminates on all valid inputs.
4. **Choose a cost model.** Identify input size, resources to measure, and assumptions about the machine or environment.
5. **Perform asymptotic analysis.** Count operations, analyze loops or recurrence relations; evaluate worst-case, average-case, or amortized cost as appropriate.
6. **Compare with lower bounds and constraints.** Check whether the algorithm is close to optimal in the chosen model and whether the cost fits practical limits.
7. **Measure and verify empirically.** Use representative data, run controlled measurements, and verify outputs.
8. **Evaluate trade-offs.** Weigh time, memory, I/O, parallelism, implementation complexity, and maintainability.

This order helps avoid optimizing a program before knowing what it needs to compute. It also avoids confusing an algorithm that can run with an algorithm that meets practical requirements.

## 9. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| If the program finishes running, it is correct | Finishing only shows termination; one must check whether the result satisfies the specification |
| Having an answer means an algorithm can always find it | An instance may have an answer; the general problem still needs an algorithm handling all inputs |
| A computable problem definitely runs fast | Computability places no practical time limit |
| O(n) is always faster than O(n log n) at every size | Constants and actual sizes can make an algorithm of a different order run faster over some input range |
| NP means unsolvable | NP describes the ability to verify a certificate in polynomial time for a Yes answer |
| Testing many cases proves absolute correctness | Finite testing can detect bugs but does not cover every input |
| A lower bound in one model applies to all models | Lower bounds depend on the computation model and assumptions |
| Adding processors always speeds up the algorithm proportionally | It depends on sequential work, synchronization, communication, and coordination overhead |

## 10. Self-check exercises

### Exercise 1: Classifying criteria

A program iterates through all elements of an array and returns the maximum value. The program finishes running, yet initializes the maximum variable to 0. Give an input that makes the program wrong and explain the three criteria to consider.

**Hint:** For an array consisting entirely of negative numbers, the result 0 is not the maximum element. The program can terminate and have linear time, yet it violates correctness. One must check whether the precondition allows negative numbers.

### Exercise 2: Solvability and efficiency

An algorithm tries every subset of a finite array to find a subset whose sum equals T. Is the problem computable? Is the algorithm efficient for all sizes?

**Reference answer:** The brute-force algorithm terminates after checking finitely many 2^n subsets and can answer accurately, so this is a computable solution. However, exponential time makes it unsuitable for many large inputs. Computability does not imply resource feasibility.

### Exercise 3: Partial correctness and total correctness

A loop only increments variable i when i is less than n, yet the loop body has a branch where i does not change. Explain why proving the result is right when the loop stops is not enough to prove the algorithm is totally correct.

**Hint:** One must additionally prove the loop always terminates. A strictly decreasing, non-negative quantity after each iteration, called a variant or termination function, can be used. If there is a branch where that quantity does not decrease, the termination argument is incomplete.

### Exercise 4: Preprocessing trade-offs

An array is queried for search multiple times. Compare two choices: linear search on the original array and sorting the array once then using binary search. What costs need to be counted?

**Reference answer:** If there are q queries, linear search has a total cost of roughly O(qn). Sorting once and then binary searching costs O(n log n + q log n), not counting auxiliary memory or copying cost if the original array must be preserved. The choice depends on query count, array size, preprocessing cost, and the requirement to preserve initial order.

## 11. Conclusion

Correctness answers whether an algorithm meets the specification. Solvability answers whether a general finite procedure exists to handle the problem, while distinguishing the existence of an answer for an instance from the computability of the problem. Efficiency evaluates the cost of time, memory, and other resources as input scale increases.

A reliable solution needs to be examined across all three dimensions. First, accurately define the problem and input domain; next, ensure the algorithm terminates and produces correct results; finally, analyze and measure resources to see whether the solution fits the scale and usage environment.
