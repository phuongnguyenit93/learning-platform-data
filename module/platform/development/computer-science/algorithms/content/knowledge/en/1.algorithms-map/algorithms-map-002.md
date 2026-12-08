# Inputs, Outputs, Processing Steps, and Termination Conditions

An algorithm is a well-defined sequence of instructions intended to solve a problem. To understand or design an algorithm, you must first answer four questions: **what does the algorithm receive, what must it produce, how does it transform the data, and when is it guaranteed to stop?** These four components form the foundational framework for reading pseudocode, drawing flowcharts, writing programs, and checking correctness.

## 1. Map of the Four Components

| Component | Question to Answer | Example: Finding a Number in an Array |
| --- | --- | --- |
| **Input** | What is the initial data, its type, and its validity conditions? | An integer array `values` and the number to find `target`. |
| **Output** | What result is considered correct; how is the "not found" case handled? | The index of the first occurrence of `target`, or `-1` if not found. |
| **Processing steps** | What operations are performed, in what order and under what conditions? | Inspect elements sequentially from left to right. |
| **Termination** | What event causes the algorithm to stop, and why does it not loop forever? | The element is found or the entire array has been checked. |

The four components must align. For example, if the output requires the **first position**, an algorithm that returns the last occurrence—even though it finds the right value—**violates the specification**. If the steps can loop indefinitely, the algorithm cannot be claimed to finish on all valid inputs.

## 2. Input: Clearly Define the Data and Valid Domain

Input is the information an algorithm needs to begin. It may be passed via function parameters, read from a file, fetched from memory, or obtained from sensors; it does **not necessarily** have to be typed on a keyboard.

When describing input, specify:

- **Type and structure:** integer, string, array, graph, list, etc.
- **Validity constraints (preconditions):** for example, the array is non-`null`, size is non-negative, data is sorted if using binary search.
- **Edge cases:** empty input, single element, duplicates, negative values, very large data.
- **Mutability:** may the algorithm modify the input in place or must it leave it unchanged?

For the `firstIndexOf(values, target)` problem, we specify that `values` is a **non-`null`** `int` array, which may be empty, and `target` is any `int`. The array does not need to be sorted. Passing `null` violates the precondition, and the demonstration program will explicitly report an error.

A specification missing constraints easily leads to a buggy implementation: binary search is only correct when data obeys a sorted order, whereas sequential search does not require that condition.

## 3. Output: Precisely Define the Meaning of the Result

Output is the result the algorithm commits to providing. It can be a value, a dataset, an updated state, or an observable action. **Printing to the screen is only one way to present output**, not its sole definition.

In the first-occurrence search problem:

- If `target` is in the array, return the smallest index `k` such that `values[k] == target`. Indexing starts at `0`.
- If no matching element exists, return `-1`. This convention is unambiguous because valid array indices are non-negative.
- The algorithm does not modify the elements of `values`.

This is the **postcondition**: for a result `k >= 0`, we must have `values[k] == target` and every position before `k` must differ from `target`; for a result of `-1`, no element equals `target`.

Writing out the postcondition distinguishes a result that "looks plausible" from one that truly satisfies the requirement. If the valid result domain also includes `-1`, a different mechanism is needed to report "not found" (such as a result type with a status flag).

## 4. Processing Steps: Express as a Sequence of Executable Operations

A processing step should be **clear, finite, and well-defined**: which data it reads, what condition it checks, how it updates state, and which step comes next. The basic control structures are **sequence**, **branching**, and **iteration**.

For sequential search, the steps are:

1. Set index `i = 0`: start at the first element.
2. If `i < values.length`, compare `values[i]` with `target`.
3. If equal, return `i` immediately; because we scanned from left to right, this is the first position.
4. If not equal, increment `i` by `1` and return to step 2.
5. If `i == values.length`, meaning the entire array has been checked without finding it, return `-1`.

This can be described independently of any programming language using pseudocode:

```text
firstIndexOf(values, target):
    require values is a valid non-null array
    i <- 0
    while i < length(values):
        if values[i] == target:
            return i
        i <- i + 1
    return -1
```

Pseudocode clarifies the logic; it is not a Java program to compile directly. The state `i` links the steps together: each time the target is not yet found, it records one more inspected position.

### Tracing a Run

Given `values = [4, 9, 2, 9]` and `target = 2`:

| Check | `i` | `values[i]` | Result |
| --- | ---: | ---: | --- |
| 1 | 0 | 4 | Not equal to 2; increment `i` to 1. |
| 2 | 1 | 9 | Not equal to 2; increment `i` to 2. |
| 3 | 2 | 2 | Equal to 2; return `2` and stop. |

If we change `target = 7`, the loop scans all four elements, then `i = 4`; the condition `i < 4` becomes false and the function returns `-1`.

## 5. Termination Conditions: Having a Stopping Point and Making Progress

The **loop continuation condition** differs from the **termination condition of the entire algorithm**. In the example, `i < values.length` states when there are still elements to inspect. The function has two valid exit paths:

1. **Found:** `return i` exits the function immediately, even when unexamined elements remain in the array.
2. **Exhausted:** `i` reaches `values.length`; the loop ends and `return -1` executes.

Stating a stopping condition is not enough; you must explain why that condition will be reached. For a finite array of length `n`, at the start of each iteration `0 <= i < n`. If the function has not returned, `i++` increases `i` by exactly one. The quantity `n - i` is a non-negative integer that decreases after every non-terminating iteration, so it cannot decrease forever. Hence, the function stops after at most `n` comparisons on any valid array.

If the step incrementing `i` is omitted, whenever the first element differs from `target`, the algorithm keeps checking the same position repeatedly: this is an **infinite loop** bug. Using the condition `i <= values.length` causes an out-of-bounds access at `i == values.length`.

In other problems, proving progress may rely on a shrinking search interval, a decreasing count of remaining tasks, or a counter approaching a bound. For recursive algorithms, you similarly need a **base case** and recursive calls that make the problem smaller.

## 6. Runnable Java 17+ Implementation

Create the file `FirstIndexDemo.java`:

```java
public class FirstIndexDemo {
    public static int firstIndexOf(int[] values, int target) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }

        int i = 0;
        while (i < values.length) {
            if (values[i] == target) {
                return i;
            }
            i++;
        }
        return -1;
    }

    public static void main(String[] args) {
        int[] values = {4, 9, 2, 9};

        System.out.println(firstIndexOf(values, 2));
        System.out.println(firstIndexOf(values, 9));
        System.out.println(firstIndexOf(values, 7));
        System.out.println(firstIndexOf(new int[0], 7));
    }
}
```

Compile and run in the directory containing the file:

```bash
javac FirstIndexDemo.java
java FirstIndexDemo
```

Standard output:

```text
2
1
-1
-1
```

Step-by-step explanation: `2` is at index `2`; the first occurrence of `9` is at index `1`; `7` is not in the array; an empty array has no elements to search. For an empty array, the `while` loop executes zero times and the function still returns a valid result. For `values == null`, the function explicitly throws `IllegalArgumentException`, because the input fails the precondition.

In the code above, `return` passes **the algorithm's result** back to the caller; `System.out.println` in `main` merely lets the learner observe those results.

## 7. Checking Correctness, Edge Cases, and Cost

There are two separate questions:

- **Correct result:** if the function returns `k`, is `k` truly the first index or `-1` according to the convention?
- **Guaranteed termination:** does the function stop for every input satisfying the preconditions?

A brief argument for result correctness: before each check of `values[i]`, all positions from `0` to `i - 1` have been confirmed **not equal to** `target`. When an element equals `target`, `i` is therefore the first position. If the loop finishes normally, every position has been checked and none equaled `target`, so `-1` is right. Combined with the argument that `n - i` decreases from section 5, the algorithm both produces the right result and terminates.

| Case | Input | Expected Result |
| --- | --- | --- |
| Found immediately | `[5, 8]`, search `5` | `0` |
| Duplicate elements | `[9, 2, 9]`, search `9` | `0` (first position) |
| Found only at the end | `[3, 6, 4]`, search `4` | `2` |
| Not found | `[3, 6]`, search `1` | `-1` |
| Empty array | `[]`, search `1` | `-1` |

For an array of `n` elements, the worst-case time is **O(n)** because all `n` elements may have to be checked; when the first element matches, only one comparison is needed. Auxiliary space is **O(1)** because only the index variable `i` is needed. Complexity tells how resource usage grows, but **does not replace** proving correctness and termination.

## 8. Process for Applying the Four Components to a New Problem

1. **Write the input:** name, type, valid domain, empty data, and special conditions; determine whether the data may be mutated.
2. **Write the output:** exact value, success/failure cases, and return convention; try expressing it with preconditions/postconditions.
3. **Write the processing steps:** what state it starts in, what operations it performs, what conditions it checks, and what it updates; step through by hand on a small example.
4. **Write the termination condition:** list every exit path; for loops/recursion, identify a progressing quantity or shrinking range approaching a stopping point.
5. **Review:** test typical, empty, single-element, duplicate, and no-solution cases; only then analyze time and space.

A short description template useful for many problems is: "Given **input** X satisfying condition A, execute **steps** B to produce **output** Y satisfying condition C; the process **terminates** because each iteration moves quantity D closer to a finite limit."

## 9. Common Pitfalls

- **Vague problem statement:** "find an element" does not say which position when duplicates exist. Clarify the output before choosing processing steps.
- **Missing preconditions:** applying an algorithm that requires sorted data to arbitrary data, or ignoring `null`/empty arrays.
- **Equating results with screen printing:** a function must return a value for other components to use; printing is only for display.
- **Forgetting to update the loop variable:** the continuation condition stays true, causing an infinite loop.
- **Boundary errors:** using `<=` instead of `<` when indexing arrays, causing an out-of-bounds error.
- **Thinking only about the success branch:** failing to define the result when the scan finishes without finding a match.
- **Confusing `break` with `return`:** `break` only exits the nearest enclosing loop, whereas `return` ends the method and provides a return value (if any).

## 10. Self-Check

**Question 1.** With `[6, 6, 1]` and `target = 6`, what does the function return? **Answer:** `0`, because the first occurrence is required.

**Question 2.** For an empty array, does the loop fail to terminate because the element is not found? **Answer:** No. The condition `0 < 0` is false from the start; the function returns `-1`.

**Question 3.** Why is `i++` important, and does it guarantee termination when the target is not found? **Answer:** It decreases the number of unexamined elements `n - i` by one on each iteration; since `n` is finite, eventually `i == n` and the function terminates.

**Question 4.** To change the requirement to "return the last position," what must change? **Answer:** First change the **output specification**; then adjust the processing steps so it does not return immediately on the first match (or scan from back to front), while re-verifying termination and correctness.
