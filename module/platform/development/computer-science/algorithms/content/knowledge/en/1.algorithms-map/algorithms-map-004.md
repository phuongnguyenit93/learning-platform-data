# From Concrete Examples to a General Solving Rule

A solution for **one dataset** is not necessarily an **algorithm**. When studying algorithms, we need to move from "for these numbers, what is the answer?" to "for every valid input of the same problem type, what steps must be taken to always produce the right answer?" This process is called **generalizing a solution**.

Conceptual map of this lesson:

**Concrete example → Problem specification → State to track → Update rule → General algorithm → Correctness argument → Testing.**

## 1. Distinguishing an Example, a Procedure, and a General Rule

Suppose we need to find the largest number in a sequence:

- Example input: **[3, 9, 2, 7]**.
- Example output: **9**.
- Manual method: look at each number, remember the largest number seen so far, and return that number.

The number 9 is just the answer for **one instance**. Saying "pick the second number" is not a general rule either: it happens to work on this example, but fails on `[9, 3, 2, 7]`. A rule with broad applicability is:

> Remember the largest element among those already seen. Whenever a larger element is encountered, replace the remembered value. Once the entire sequence has been seen, the remembered value is the answer.

This rule does not depend on a fixed length, the position of the largest element, whether numbers are positive, or whether the sequence is sorted. However, it still has an **applicability condition**: the sequence must contain at least one element for a maximum to exist.

## 2. Turning the Story into a Clear Specification

Before writing code, define what is allowed to vary across examples and what must always hold.

| Component | Specification for Maximum-Value Search |
| --- | --- |
| Input | Integer array `a` of length `n ≥ 1` |
| Output | A value `m` that is an element of `a` and `m ≥` every element in `a` |
| Precondition | `a` is non-`null` and non-empty |
| Invalid input | Report an explicit error, e.g., `IllegalArgumentException` |
| Other requirements | No sorting required, do not modify the input array |
| Size measure | `n =` number of elements in the array |

A specification prevents two mistakes: treating an accidental property of an example as a general assumption, or overlooking edge inputs so the solution only works on "nice" data.

**Distinguish three levels:** a **test case** is one input paired with an expected output; a **specification** defines what right/wrong means for all valid inputs; an **algorithm** is a finite procedure to compute an output meeting that specification.

## 3. Observing Step by Step to Identify the State to Store

For `[3, 9, 2, 7]`, we do not need to remember every comparison made. One variable **`best`** representing the largest number in the scanned prefix suffices.

| Step | Element Examined | `best` After Step | Explanation |
| --- | ---: | ---: | --- |
| Initialize | 3 | 3 | Examined subarray has only the first element |
| Check index 1 | 9 | 9 | 9 is greater than 3 |
| Check index 2 | 2 | 9 | 2 is not greater than 9 |
| Check index 3 | 7 | 9 | 7 is not greater than 9 |
| Finish | — | 9 | All elements have been examined |

What matters is not the numbers `3, 9, 2, 7`; it is the **meaning of `best`** after each step. We can state a property that holds throughout the loop:

**Loop invariant:** after processing elements from index `0` through `i`, `best` equals the largest value in that exact segment.

From the invariant, we derive the update rules:

1. Initialize `best = a[0]`, because it is the only examined element.
2. For each index `i` from `1` to `n − 1`, compare `a[i]` with `best`.
3. If `a[i]` is greater than `best`, set `best = a[i]`; otherwise, keep it unchanged.
4. After scanning the whole array, return `best`.

This is a **linear-scan state-maintenance pattern**. It describes how to process an entire class of inputs rather than memorizing a few isolated answers.

## 4. Expressing the Rule as Pseudocode

~~~text
MAXIMUM(a):
    require a is non-null and length of a is at least 1
    best <- a[0]
    for i from 1 to length(a) - 1:
        if a[i] > best:
            best <- a[i]
    return best
~~~

Pseudocode focuses on the processing rule. When translating to a programming language, what must be preserved are the specification, the traversal order, and the meaning of `best`; variable names or syntax may differ.

## 5. Complete Implementation in Java 17+

Save the code below in **`GeneralizeMaximum.java`**:

~~~java
public final class GeneralizeMaximum {
    private GeneralizeMaximum() {
    }

    public static int maximum(int[] numbers) {
        if (numbers == null || numbers.length == 0) {
            throw new IllegalArgumentException(
                "numbers must not be null or empty"
            );
        }

        int best = numbers[0];
        for (int i = 1; i < numbers.length; i++) {
            if (numbers[i] > best) {
                best = numbers[i];
            }
        }
        return best;
    }

    public static void main(String[] args) {
        System.out.println(maximum(new int[] {3, 9, 2, 7}));
        System.out.println(maximum(new int[] {-7, -2, -11}));
        System.out.println(maximum(new int[] {42}));
        System.out.println(maximum(new int[] {9, 9, 3}));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac GeneralizeMaximum.java
java GeneralizeMaximum
~~~

Standard output:

~~~text
9
-2
42
9
~~~

Case explanations: the first array illustrates the normal path; the all-negative array proves we must not default the maximum to `0`; the single-element array tests initialization; the duplicate-value array proves the rule remains valid when multiple elements tie for largest. The `maximum` method rejects `null` or empty arrays with an exception because the specification defines no maximum value for those two inputs. It does not mutate the array's elements.

## 6. Why Is the Algorithm Correct for All Valid Inputs?

A few passing examples **do not constitute a proof**. We prove correctness using the invariant from section 3.

**Initialization:** before the first iteration, `best = a[0]`. Thus `best` is the largest value in the segment containing only `a[0]`. The invariant holds.

**Maintenance:** suppose that before examining `a[i]`, `best` is the largest value in `a[0…i−1]`. There are two possibilities:

- If `a[i] > best`, the new element is larger than every preceding element. Setting `best = a[i]` preserves the invariant.
- If `a[i] ≤ best`, no new element exceeds `best`. Keeping `best` also preserves the invariant.

**Termination:** the index `i` increases on each iteration and is bounded by the finite length `n`, so the loop stops. Upon stopping, all elements `a[0…n−1]` have been examined. By the invariant, `best` is the largest value of the entire array, matching the specification.

These are three verification questions reusable across many algorithms: **does the invariant hold at the start; does each step preserve it; upon termination, does the invariant imply the required result?**

## 7. Evaluating Efficiency After Having a Correct Rule

For `n` elements, the program performs **`n − 1` comparisons** between the new element and `best`; thus time complexity is **O(n)**. Only one `best` variable and one loop index variable are used, so auxiliary space is **O(1)**, excluding the caller-supplied input array.

In the comparison model for unsorted data, knowing the largest element with certainty requires considering the effect of every element; linear traversal is appropriate and achieves the optimal `n − 1` comparisons. Do not assume "general" means "fastest": it must first be **correct across the input domain**, and only then can implementations be compared on costs and constraints.

## 8. Testing to Catch Rules That Only Work by Coincidence

| Test Group | Input | Expected Result | What Is Checked |
| --- | --- | --- | --- |
| Typical | `[3, 9, 2, 7]` | `9` | Full traversal and update |
| Maximum at start | `[9, 3, 2, 7]` | `9` | Position independence |
| Maximum at end | `[2, 3, 7, 9]` | `9` | Last element not skipped |
| All negative | `[-7, -2, -11]` | `-2` | Not initializing `best = 0` |
| Single element | `[42]` | `42` | Loop can run 0 times |
| Duplicate values | `[9, 9, 3]` | `9` | Distinct values not required |
| `int` boundary values | `[Integer.MIN_VALUE, Integer.MAX_VALUE]` | `Integer.MAX_VALUE` | Correct comparison at bounds |
| Empty or `null` array | `[]` or `null` | `IllegalArgumentException` | Clear input contract |

Beyond test cases, **properties** can check many generated datasets: the result must be an element present in the array; no element may exceed the result; permuting element order must not change the maximum value; adding a copy of an existing element must not change the result. These properties verify the general rule without relying on a single fixed example.

## 9. Common Over-Generalization Pitfalls

**Memorizing the answer's position:** "In the example above the second element was largest, so always take the second element." This is memorizing a data pattern, not an algorithm.

**Inventing unstated assumptions:** "The sequence is sorted ascending, so take the last element." Only valid if ascending order is an official precondition of the problem; it fails on unsorted arrays.

**Initializing with an arbitrary convenient value:** `best = 0` fails on `[-7, -2, -11]`. Initializing with `a[0]` makes "one element already examined" an invariant that holds from the start.

**Mishandling loop bounds:** scanning only up to `n − 2` can miss a maximum at the end; scanning up to `n` accesses out of bounds. In Java, valid indices are `0` through `n − 1`.

**Testing only favorable cases:** examples with positive numbers and multiple elements fail to test all-negative, single-element, duplicate, or invalid inputs.

**Forgetting to state the output clearly:** "find the largest number" returns a **value**; "find the first position of the largest number" returns an **index**. Two closely related specifications differ and require different tracked state.

## 10. Applying the Same Thinking to Other Problems

Not every algorithm is a single linear loop, yet **the progression from example to specification and invariant** applies very broadly. For **counting even numbers in an array**, replace `best` with `count`, initialize `count = 0`, and increment `count` when the current element is even. The invariant is now: *`count` equals the number of even elements in the scanned prefix*. The method for finding the invariant is the same; the update rule changes with the goal.

Even in maximum-finding, merely changing the requirement to **the first position of the largest value** forces us to store both `bestValue` and `bestIndex`. When a new element is **strictly greater than** `bestValue`, update both; when equal, keep the old index to preserve the "first" requirement. For example, `[5, 9, 9, 3]` returns index `1` if 0-based. Changing `>` to `≥` yields index `2`, solving a different problem. This illustrates why rules must be derived from the **specification**, not just the shape of examples.

## 11. Practical Workflow for a New Algorithm Problem

1. **Restate the requirement:** what is the input, what is the exact output, how many objects are there, and what conditions or limits apply?
2. **Solve a small example by hand:** describe the operations actually performed, avoiding treating accidental values or positions as rules.
3. **Find the minimal information to remember:** after each step, what must hold true about the processed portion (invariant/state)?
4. **Derive the update rule:** when adding an element or performing an operation, how must the state change so the invariant remains true?
5. **Determine stopping conditions and error specs:** does the process terminate for all valid inputs; how are invalid inputs handled?
6. **Write pseudocode before writing code:** verify each line against the derived rule; do not mix in assumptions that only held in the initial example.
7. **Prove and test:** check initialization–maintenance–termination, counterexamples, boundary data, complexity, and properties independent of sample data.

**Self-Check:** If `[3, 9, 2, 7]` is replaced by any other array of length `≥ 1`, is every step in your solution still well-defined? If yes, and the invariant proves the output satisfies the specification, you have moved from a single instance to a **general solving rule**.
