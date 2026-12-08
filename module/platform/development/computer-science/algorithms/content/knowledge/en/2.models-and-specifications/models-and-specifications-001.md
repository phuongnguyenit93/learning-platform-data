# Turning Requirements into an Input–Output Contract

## 1. What Is an Input–Output Contract?

When given a requirement such as "find element x in a sequence," an algorithm designer does not yet have enough information to write a correct program: is the sequence sorted, can it be empty, if x appears multiple times which position should be taken, and what should be returned if it is not found? An **input–output contract** is a verifiable specification describing the conditions the caller must satisfy and the guarantees the algorithm must fulfill.

A contract answers three questions: **what it receives**, **what it guarantees**, and **under what conditions**. It forms the boundary between business requirements and a concrete implementation. Different algorithms can satisfy the same contract; only when the contract is clear can you choose an algorithm, prove correctness, and design tests.

Common components:

| Component | Questions to Lock Down |
| --- | --- |
| Goal | What problem does the task solve, and what counts as a correct result? |
| Inputs | What are the data types, structures, units, value domains, sizes, and indexing conventions? |
| Preconditions | What properties must the data satisfy for the algorithm to guarantee the result, such as a nondecreasingly sorted array? |
| Outputs | What is the return type and the meaning of each value, including when no solution exists? |
| Postconditions | What is the exact relationship between the initial input and the output? |
| Errors and edge cases | How are null, empty, invalid, out-of-bounds, or no-result inputs handled? |
| Side effects | Does it mutate the input, write state, perform I/O, or change element order? |
| Quality constraints | At what level and under what assumptions must time, memory, stability, and determinism be guaranteed? |

**A precondition differs from runtime validation.** For example, "the array is sorted in nondecreasing order" may be the caller's responsibility; the method does not necessarily scan the entire array to confirm it. If the API wants to actively reject every unsorted array, that is an additional commitment with its own checking cost and must be stated in the contract.

## 2. Process for Turning Natural Requirements into a Contract

### Step 1 — Separate the Goal from the Implementation Approach

Identify the verb and the object: *find position*, *sort*, *count*, *choose path*, *optimize cost*. Record the success criteria from the user's perspective. Do not prematurely default to binary search, dynamic programming, or a specific data structure before clarifying the constraints.

For example, "find an element" is still a vague requirement; "return the smallest index of an element equal to x in an int array sorted in nondecreasing order" is a verifiable goal.

### Step 2 — Standardize Input Data

Each parameter needs a name, type, value domain, and meaning:

- Type: integer, floating-point number, string, array, list, graph, set, or record.
- Size: is empty valid; bounds on n and length; whether the data can contain duplicate elements.
- Structural properties: sorted, valid vertices, directed graph, nonnegative weights, normalized strings or not.
- Conventions: 0-based or 1-based indexing, closed or half-open intervals, measurement units, and value ranges.
- Ownership: whether the input may be modified or must remain unchanged.

A "nonnegative" condition must not be implicitly assigned to data if the requirement has not permitted it. Missing points must be clarified or recorded as approved assumptions; do not silently turn assumptions into facts.

### Step 3 — Define Preconditions

Write down the conditions that hold before execution, for example:

- Array a is non-null.
- For every i from 0 to n−2, a[i] ≤ a[i+1] (nondecreasing).
- Parameter k lies in the range 0 ≤ k ≤ n.
- For shortest-path problems using Dijkstra, edges have nonnegative weights.

Distinguish between **valid inputs** (within the domain the algorithm commits to solve) and **invalid inputs** (which may be rejected or fall outside guarantees). Do not arbitrarily equate "empty data" with "invalid data": an empty array is completely valid for many search algorithms.

### Step 4 — Define the Result Using Postconditions

Do not stop at "returns the exact result." Specify what the result proves. For example, if returning the index r of the first occurrence:

- When r ≥ 0: r is a valid index, a[r] equals x, and there is no index j smaller than r with a[j] equal to x.
- When r = −1: there exists no index i with a[i] equal to x.
- The input array after the call has the same contents as before the call.

If the output is a set or sequence, specify ordering, duplicates, stability, and whether the original data may be modified. For problems with multiple valid answers, decide whether any answer satisfying the condition is accepted or specify a tie-breaking rule.

### Step 5 — Define Special Branches and Errors

Record a scenario table: empty data, no solution, multiple solutions, invalid parameters, extreme bounds. Clearly distinguish **no valid result exists** from **cannot process the input**. For example, in search: not finding x returns −1; a null array throws an exception; an empty array returns −1.

If exceptions are part of the contract, record the exact exception type and trigger condition. If a precondition is not checked in code, do not claim that the method will actively detect every violation.

### Step 6 — Lock Down Side Effects and Non-Functional Constraints

Specify whether the algorithm is pure or mutates external state, whether it preserves the input, and whether deterministic results are required. Only state complexity when assumptions about input size and cost model are recorded. For instance, binary search on a sorted random-access array takes O(log n) time and O(1) auxiliary space; if it must verify sortedness itself via a scan, the overall time is no longer O(log n).

### Step 7 — Write Reference Examples and Traceability

For every important clause in the contract, create at least one example or test capable of refuting a faulty implementation. In particular, test minimum values, maximum values, not-found cases, duplicates, and empty states. Finally, map each sentence in the requirement to a contract clause or a point requiring clarification.

## 3. Reusable Contract Template

~~~text
Task name:
Observable goal:
Inputs:
  - name, type, value domain, structure, bounds, conventions
Preconditions:
  - properties the caller must guarantee
Outputs:
  - type and meaning of each value form
Postconditions:
  - verifiable relation between pre-call input and output
Special cases:
  - empty, duplicates, no solution, extremes
Invalid inputs:
  - handled via exception, error code, or outside guaranteed scope
Side effects:
  - permitted mutations and what must remain unchanged
Constraints:
  - time/memory/stability/determinism, along with assumptions
Examples and acceptance tests:
  - inputs, expected results, and properties to verify
~~~

This template is independent of programming language. When translating to Java, data types, return values, and exceptions should match the method signature and API documentation; the contract must not depend on loop variable names or implementation strategies.

## 4. Full Example: Finding the First Position in a Sorted Array

### 4.1. From a Vague Requirement to a Precise Specification

Initial requirement: "Given an array and an integer x, find the position of x."

Mandatory questions to resolve: is the array sorted; is indexing 0-based or 1-based; how are duplicates handled; what is returned if not found; is an empty array valid; may the array be modified?

Locked-down contract for this example:

| Property | Commitment |
| --- | --- |
| API | firstIndexOf(int[] a, int target) returns int |
| Valid input | a is non-null, may be empty, sorted in nondecreasing order |
| Convention | 0-based indexing; elements may contain duplicates |
| Result when found | Smallest index i such that a[i] == target |
| Result when not found | −1 |
| a == null | Throws IllegalArgumentException |
| a is unsorted | Violates precondition; result is not guaranteed and detection is not promised |
| Side effects | Does not modify a |
| Complexity | O(log n) time, O(1) auxiliary space, where n = a.length and a is sorted |

Written in logical form for valid inputs:

- **P (precondition):** a ≠ null and for every i in [0, n−2], a[i] ≤ a[i+1].
- **Q (postcondition):** if result r = −1 then no element equals target; if r ≥ 0 then 0 ≤ r < n, a[r] = target, and for every j < r, a[j] ≠ target. In both cases, a remains unchanged.
- **Additional error branch:** a == null is checked and triggers IllegalArgumentException.

Hoare notation **{P} A {Q}** expresses: if P holds and algorithm A terminates normally, Q must hold. This is a statement of *partial correctness*; for total correctness, one must also prove that A terminates. Exceptions are specified in a separate error branch.

### 4.2. Java 17+ Implementation

~~~java
import java.util.Arrays;

public final class FirstOccurrenceContract {
    private FirstOccurrenceContract() {}

    /**
     * Precondition: a is non-null and sorted in nondecreasing order.
     * Returns the smallest index containing target, or -1 if absent.
     * Does not modify a. An unsorted array violates the precondition.
     */
    public static int firstIndexOf(int[] a, int target) {
        if (a == null) {
            throw new IllegalArgumentException("a must not be null");
        }

        int left = 0;
        int right = a.length; // Search interval [left, right).

        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] < target) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }

        return left < a.length && a[left] == target ? left : -1;
    }

    public static void main(String[] args) {
        int[] data = {1, 2, 2, 2, 5};

        System.out.println(firstIndexOf(data, 2));
        System.out.println(firstIndexOf(data, 4));
        System.out.println(firstIndexOf(new int[0], 7));
        System.out.println(Arrays.toString(data));
    }
}
~~~

Save as **FirstOccurrenceContract.java**, then run:

~~~bash
javac FirstOccurrenceContract.java
java FirstOccurrenceContract
~~~

Standard output on stdout:

~~~text
1
-1
-1
[1, 2, 2, 2, 5]
~~~

Explanation: the first index of 2 is 1; 4 does not appear; an empty array does not contain 7; reprinting the array confirms this example does not alter the data. Checking once by printing the array is not a general proof that the function never mutates any input; that property must also be tested or deduced from the function body.

**Why use the half-open interval [left, right)?** The algorithm finds the first position where the value is not less than target (lower bound). Starting with left = 0 and right = n; at each step, if a[mid] < target then the answer must lie to the right of mid, otherwise the answer may be mid or to the left. When left = right, this index is the lower bound position; we additionally check whether it equals target.

Loop invariant:

1. 0 ≤ left ≤ right ≤ n.
2. Every index i < left has a[i] < target.
3. Every index i ≥ right has a[i] ≥ target.

Initially the excluded regions are empty, so the invariant holds. The sortedness of a ensures each update branch preserves the invariant. Upon termination, left = right, so every position before left is less than target, and every position from left onward is greater than or equal to target. Therefore, if a[left] equals target then left is the smallest index satisfying the requirement; otherwise target does not appear. Every iteration shortens the search interval, so the algorithm terminates. The expression **left + (right − left) / 2** avoids the risk of integer overflow from directly adding left + right.

### 4.3. Test Suite Derived from the Contract

| Input Data | target | Expected Result | Clause Tested |
| --- | ---: | ---: | --- |
| [] | 7 | −1 | Empty array is valid |
| [4] | 4 | 0 | Single element, found |
| [4] | 3 | −1 | Single element, not found |
| [1, 2, 2, 2, 5] | 2 | 1 | Multiple duplicates, takes first position |
| [1, 3, 5] | 4 | −1 | Value lies between two elements |
| [−2147483648, 0, 2147483647] | 2147483647 | 2 | int type boundary |
| null | 2 | IllegalArgumentException | Invalid data branch |

Beyond the example table, test the general property: for any valid sorted array, the result is always −1 or a valid index; if the result is an index, the element at that position equals target and no element equal to target exists to its left; the input is not modified. You can compare against a simple linear-scan algorithm as an *oracle* on small random datasets. The array [2, 1] violates the precondition and thus cannot be used to require the method to return a deterministic result under this contract.

## 5. When the Contract Changes, the Algorithm or Tests Change Too

The same statement "find x" under different contracts leads to different solutions:

| Locked-Down Requirement | Design Consequence |
| --- | --- |
| Arbitrary array, only one occurrence position needed | Can scan linearly, does not require sorting |
| Nondecreasing array, take first occurrence | Can use lower bound as in the example |
| Nondecreasing array, take last occurrence | Needs to find the right boundary of the group of elements equal to x |
| Unsorted array, must return index in the original array | Cannot sort and lose position info without storing a mapping |
| Must detect unsorted array | Needs to define error reporting and account for extra checking cost |

Second example: "return an ascending sorted copy of an integer sequence." The contract should state whether the input can be null or empty; the output is a **new array**, nondecreasing, having the same multiplicity of each value as the input; the original array is unchanged. Requiring only "the resulting array is ascending" is insufficient: an algorithm returning an empty array for every input is still ascending yet loses all elements! Both the **ordering** condition and **multiset preservation of elements** must be included. If sorting records by key, it must also state whether a *stable sort* (preserving relative order of records with equal keys) is required.

For optimization requirements, postconditions usually need two parts: **a feasible output** (satisfying all constraints) and **an optimal value** (no better feasible output exists under the objective function). A low-cost solution that violates a constraint does not satisfy the contract.

## 6. From Contract to Verifiable Specification

Three layers should be kept separate:

- **Input conditions:** the caller is responsible for providing data within the committed domain; if the API checks part of it itself, state that part explicitly.
- **Output properties:** test with concrete examples, property-based tests, comparison against a simple solution, or prove using invariants.
- **Cost and side effects:** measure on representative input sizes, analyze complexity, and verify which states must remain unchanged.

Distinguish clearly: **examples** help understand meaning, **tests** catch many defects, while **proofs** explain why the result is always correct when assumptions are met. No single example substitutes for a general postcondition.

To trace requirements, a small table can be built:

| Statement in Requirement | Contract Clause | Verification |
| --- | --- | --- |
| "Find position" | Result is 0-based index or −1 | Single element; not found |
| "If it appears multiple times" | Smallest index | Array with duplicate elements |
| "Do not lose data" | Input array unchanged | Before/after comparison |
| "Fast search on sorted data" | P: nondecreasing array; O(log n) | Invariant, bisection analysis |

## 7. Common Mistakes and How to Fix Them

1. **Writing the algorithm before locking down the contract.** It is easy to choose the wrong approach when lacking information on ordering, duplicates, or empty data. Clarify the input and output domains first.
2. **Overly weak postconditions.** "Returns an ascending array" lacks element preservation; "returns a position of x" does not address the case requiring the first position. Add verifiable properties.
3. **Equating no answer with invalid input.** A valid array not containing target yields −1; a null array is handled via the declared exception branch.
4. **Hiding assumptions in the implementation.** Binary search requires ordered data; if the precondition is not published, callers may misuse it even though the code compiles.
5. **Making promises the code does not fulfill.** If sortedness is not checked, do not document that the API always throws an exception on disordered arrays. If the code mutates the array, do not document it as immutable.
6. **Ignoring preprocessing costs.** Validating or sorting data before searching changes overall complexity; it must be accounted for across the actual workflow.
7. **Testing only typical cases.** Missing empty arrays, single elements, extremes, duplicates, and not-found cases hides boundary bugs.
8. **Confusing partial correctness with termination.** An invariant explains result correctness at termination; you still need to show progress that causes the loop to end.

## 8. Pre-Implementation Self-Checklist

- Does each input have a clear type, domain, size, conventions, and validity conditions?
- Does each output value have a unique meaning, including no solution and multiple answers?
- Can the postcondition reject an incorrect answer, or does it merely repeat the requirement in vague words?
- Are empty, null, duplicate, extreme, and precondition-violation cases defined?
- Are side effects and data that must remain unchanged locked down?
- Do time/memory constraints state full assumptions and preprocessing costs?
- Is there at least one reference example per main branch, and a way to check general properties?
- Do the signature, code, error messages, tests, and API documentation adhere to the same contract?

A good contract is **specific enough to detect wrong results**, **clear enough for callers to use correctly**, and **independent enough of implementation to allow swapping algorithms while preserving promised behavior**.
