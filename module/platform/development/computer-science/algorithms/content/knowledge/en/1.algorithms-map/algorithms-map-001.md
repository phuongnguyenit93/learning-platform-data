# What Is an Algorithm and How Does It Relate to Problems, Programs, and Data?

## Learning Objectives

After this lesson, you will be able to: (1) distinguish between a **problem**, a **problem instance**, an **algorithm**, a **program**, and **data**; (2) describe a problem in terms of its input, constraints, and desired output; (3) turn a solution idea into clear steps and implement them in Java; (4) explain why how data is organized affects algorithm choice and performance; (5) perform an initial check of an algorithm's correctness, termination, and cost.

## 1. Five Interrelated Concepts

| Concept | Question Answered | Example: Finding the Largest Number |
| --- | --- | --- |
| **Problem** | What do we need to solve, for which valid inputs, and what conditions must the result satisfy? | Given a sequence containing at least one integer, return the largest value in the sequence. |
| **Problem instance** | What concrete data does a specific execution receive? | The sequence `[4, 9, 2, 9]`. |
| **Algorithm** | What finite, sufficiently clear procedure transforms valid inputs into the correct result? | Track the largest value seen so far, iterate through the remaining elements, and update when a larger number is encountered. |
| **Program** | By what tool is that procedure expressed and executed? | The `max(int[])` method written in Java and executed by the JVM. |
| **Data** | What values and representations are used as input, intermediate state, and output? | The input `int[]` array, the `best` variable, and the returned integer value. |

Typical relationship:

```text
PROBLEM (input specification + required result)
      ↓ choose a solution approach
ALGORITHM (processing steps + reasoning for correctness)
      ↓ implement using a language and data structures
PROGRAM (source code, libraries, execution environment)
      ↓ run on a data instance
OUTPUT + ACTUAL BEHAVIOR
      ↓ compare against specification
CORRECT / INCORRECT RESULT, SPEED, MEMORY
```

A **problem** can have many different algorithms; an **algorithm** can be implemented in many languages and many programs; a **program** can run on countless data instances. Therefore, "algorithm" is not synonymous with "code snippet," and a single run producing the right output does not prove that a program is correct for all valid inputs.

## 2. A Problem Must Be Specified Before Solving It

Write out all three components:

1. **Input:** What does it receive, what data types, and what sizes or value ranges?
2. **Preconditions/constraints:** Which cases are allowed; is the data already sorted; can it be empty, contain duplicates, negative numbers, or be `null`?
3. **Output/postconditions:** Which exact result is considered correct; when multiple valid results exist, which one is accepted?

Example specification for the `MAX` problem:

- **Input:** a sequence `A` of `n ≥ 1` integer elements.
- **Output:** an integer `m` belonging to `A` such that every element `x` in `A` satisfies `x ≤ m`.
- **Instances:** if `A = [4, 9, 2, 9]`, then `m = 9`; if `A = [-8, -3, -10]`, then `m = -3`.
- **Out of input scope:** an empty sequence. We must define how the program interface handles it explicitly (for example, throwing an exception), rather than arbitrarily returning `0`.

Common point of confusion: "finding the largest **value**" differs from "finding the **position** of the largest element." For `[4, 9, 2, 9]`, the unique largest value is `9`, but there are two positions that achieve the maximum (indices `1` and `3` if 0-based). If the output is an index, the specification must also state whether to take the first position, the last position, or any position. Changing the specification means changing the problem to be solved.

An algorithm is evaluated as "correct" only against the **agreed specification**, not based on a gut feeling that the result "looks reasonable."

## 3. What Characteristics Does an Algorithm Have?

An algorithm is described at a level independent of any programming language using prose, diagrams, or pseudocode. A useful description needs:

- **Clear and executable steps:** each operation has a well-defined meaning and can be completed within the computational model being used.
- **Well-defined inputs and outputs:** it is clear what data is required and what conditions define a correct result.
- **Termination on valid inputs:** the procedure must finish after a finite number of steps (for standard algorithms required for this problem).
- **Correctness:** upon termination, the result satisfies the problem's postconditions for all valid inputs.
- **Generality:** the description solves an entire class of input instances, not just a single hardcoded example.

Some algorithms involve randomness or allow multiple execution paths; therefore, **determinism in the sense of "always following the exact same sequence of steps" should not be treated as mandatory for every algorithm**. What is essential is being able to state the execution rules and the appropriate correctness criteria.

Pseudocode for `MAX`:

```text
MAX(A):
    require: A has at least 1 element
    best ← A[0]
    for i from 1 to length(A) - 1:
        if A[i] > best:
            best ← A[i]
    return best
```

The variable `best` is only intermediate state. It is not the answer from the start; it becomes the answer after the entire sequence has been processed. Assignments, comparisons, and traversal are precisely the operations the algorithm requires from the data representation.

## 4. From Algorithm to a Java 17+ Program

Below is a **complete program** that can be compiled standalone. The file name must be `AlgorithmDemo.java` because the public class is named `AlgorithmDemo`.

```java
public class AlgorithmDemo {
    public static int max(int[] values) {
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException(
                    "Array must have at least one element");
        }

        int best = values[0];
        for (int i = 1; i < values.length; i++) {
            if (values[i] > best) {
                best = values[i];
            }
        }
        return best;
    }

    public static void main(String[] args) {
        int[] numbers = {4, 9, 2, 9};
        System.out.println("Maximum value: " + max(numbers));
        System.out.println(
                "All negative: " + max(new int[]{-8, -3, -10}));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac AlgorithmDemo.java
java AlgorithmDemo
```

Exact standard output:

```text
Maximum value: 9
All negative: -3
```

Mapping between algorithm and code:

| Algorithmic Idea | Program Construct |
| --- | --- |
| Input sequence | Parameter `int[] values` |
| Precondition of having at least one element | Checking for `null`/empty and throwing `IllegalArgumentException` |
| Best value seen so far | Local variable `int best` |
| Traversing unexamined elements | `for` loop with index `i` |
| Updating the provisional result when a larger number is seen | `if` statement and assignment |
| Output | `return best` |

Choosing to **throw an exception** for `null`/empty is the behavior of the program's interface when called outside the stated preconditions; a different API could be designed, but the contract must be clearly documented. This algorithm does not add or multiply integers, so there is no risk of arithmetic overflow from sums/products; all `int` values, including negative numbers, can be compared directly. Initializing `best = 0` is a bug because it returns the wrong result when all elements are negative.

## 5. Why Is the Algorithm Above Correct and Terminating?

We use a **loop invariant** to reason about correctness, rather than just testing a few examples:

- **Initialization:** before the first iteration, `best = A[0]` is the largest value of the sole examined element.
- **Maintenance:** suppose that after examining elements `A[0]` through `A[i-1]`, `best` is the largest value in that segment. When examining `A[i]`, if `A[i] > best`, we set `best = A[i]`; otherwise we keep it unchanged. In both cases, `best` is again the largest value among the examined elements.
- **Termination:** when the loop terminates, all `n` elements have been examined; by the invariant, `best` is the largest value in the entire sequence, matching the postcondition.

The loop starts at `i = 1`, increments by one each iteration, and stops when `i = n`; because `n` is finite, it performs exactly `n - 1` iterations. The case `n = 1` does not enter the loop and returns the single element directly. Termination and correctness are two separate questions: a program can terminate quickly yet return the wrong answer, or execute valid steps yet never finish.

## 6. How Does Data Affect an Algorithm?

**Data is the subject being processed, but how data is represented also determines which operations are convenient and how costly they are.**

- **Values:** negative elements, duplicates, large sizes, or empty data create specific cases that must be handled.
- **Types and representations:** `int`, `long`, strings, objects, or floating-point numbers have different value ranges and comparison rules. For example, floating-point `NaN` does not follow standard ordering comparisons, so an integer problem contract cannot be blindly applied to every type.
- **Data structures:** an array typically provides `O(1)` indexed access; with a linked list, finding an element at an arbitrary index usually requires traversing nodes. The same algorithmic idea can have completely different costs when the data structure changes.
- **Intermediate state:** the variable `best` stores enough information to solve the maximum-finding problem without making a copy of the entire sequence.
- **Data constraints:** if we know in advance that the sequence is sorted, we can exploit that condition; if the data does not satisfy it, an algorithm relying on that condition may fail.

Example: the problem of **finding a value `x` in an array** (outputting an index containing `x`, or `-1` if not found):

| Approach | Key Condition | Single-Lookup Cost | Trade-off |
| --- | --- | --- | --- |
| Sequential scan | Array does not need to be sorted | `O(n)` worst case | Simple, no data preparation required |
| Binary search | Array is **sorted** in the same comparison order with efficient indexed access | `O(log n)` worst case | Cannot be used directly on an unsorted array |
| Hash index | Build an auxiliary lookup structure and define duplicate-key handling | Typically near `O(1)` expected per query, depending on hashing assumptions | Costs time to build the index and extra memory; worst case can be slow |

If we only search once in an unsorted array, the cost of **sorting first** (for example `O(n log n)` with a suitable sorting algorithm) can exceed a sequential `O(n)` scan. However, when many queries are needed on the same dataset, the preparation cost can pay off. If the requirement is "find the index in the original array," sorting also changes element positions: the program must preserve original indices or adjust the specification.

This shows that **inputs, assumptions, usage frequency, and output format** determine which algorithm to choose. One cannot declare an algorithm "the best" while ignoring the problem context.

## 7. Evaluating the Algorithm vs. Evaluating the Program

Correctness comes first; only then do we look at resource costs.

For the `MAX` algorithm on an array of `n` elements:

- There are exactly `n - 1` comparisons `A[i] > best` when `n ≥ 1`.
- **Time:** `O(n)` because the number of operations scales linearly with `n`; to find the maximum in an arbitrary sequence in the comparison model, every element must be inspected.
- **Auxiliary space:** `O(1)` because only `best` and `i` are needed, excluding the memory storing the input array.
- **Measured runtime:** also depends on data size, JVM, hardware, JIT, and environment; `O(n)` notation describes the growth rate with `n`, not an exact millisecond count.

Two different programs can implement **the same algorithm** with the same asymptotic complexity yet have different measured speeds due to data layout, allocation, libraries, or optimizations. Conversely, two programs solving the same problem can use **two different algorithms** with different complexities. When benchmarking, verify correctness, use representative data, state sizes clearly, and measure in a comparable environment.

Do not confuse them: `O(n)` does not mean always faster than `O(n log n)` for every `n` and every machine; it only describes asymptotic growth characteristics under the corresponding analysis model.

## 8. Process for Choosing and Implementing an Algorithm

1. **State the problem:** write input, output, preconditions/postconditions; clarify empty cases, duplicates, negatives, ordering, and indexing conventions.
2. **Create test examples:** include typical cases, edge cases, and counterexamples against flawed ideas.
3. **Propose an algorithm:** write language-independent steps; list assumptions such as "the array is sorted."
4. **Explain correctness and termination:** use invariants, partition arguments, induction, or other suitable reasoning.
5. **Choose the data representation:** weigh required operations, memory limits, access costs, and conversion costs.
6. **Implement as a program:** define data types, API, input validation, error handling, and return values.
7. **Test and measure:** compare outputs against the specification on representative data; then evaluate time/memory and optimize if needed.

Four common misconceptions:

- **"Working code means a correct algorithm."** Successful compilation only means valid syntax; correctness depends on the specification and all valid inputs.
- **"Passing examples proves the solution."** A few test cases do not replace a proof/argument; tests help uncover bugs and increase implementation confidence.
- **"Changing the data structure does not affect the solution approach."** An algorithm relying on random access may lose efficiency when used with a sequential-access structure.
- **"Complexity decides everything."** You must also consider input conditions, correctness, preprocessing cost, memory, and real system requirements.

## 9. Self-Check

**Question 1.** For `A = [-8, -3, -10]`, what does `max` return? Why is initializing `best = 0` wrong?

**Question 2.** Do the problems "return the largest **value**" and "return the **first position** of the largest value" have the same postcondition? Consider `[4, 9, 2, 9]`.

**Question 3.** The array `[8, 1, 5]` is unsorted. Can standard binary search be applied directly?

**Question 4.** Are a Java method and a Python function that both scan linearly to find the maximum necessarily two different algorithms?

**Question 5.** Can a maximum-finding program be both correct and use `O(1)` auxiliary memory? Point out which data still needs to be stored outside auxiliary memory.

**Suggested Answers:** (1) `-3`; initializing to `0` fails when all elements are negative. (2) No: the respective results are `9` and index `1` (0-based). (3) No, because the sorted assumption is violated. (4) No; they can be two implementations of the same algorithm. (5) Yes, like the program in section 4; the input array still occupies memory as input data, but it is not counted in the algorithm's **auxiliary** memory.

## Key Takeaways

The **problem** defines what must be achieved; the **algorithm** describes the steps to achieve it; the **program** implements the algorithm for a machine to run; **data** is both the object of processing and a factor shaping the approach and cost. To evaluate a solution, start from the input/output contract, prove that the steps are correct and terminate, and only then discuss the performance of a specific implementation.
