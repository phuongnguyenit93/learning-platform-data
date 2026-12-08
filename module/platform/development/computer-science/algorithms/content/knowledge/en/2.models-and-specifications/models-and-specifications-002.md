# Preconditions, Postconditions, and Invalid Cases

## 1. Why Does an Algorithm Need a Specification?

An algorithm is more than just computation steps. For others to use, prove, and test it properly, we must state clearly **which inputs are accepted**, **which results are guaranteed**, and **what happens when an input is invalid**. These three parts form the contract between the caller and the algorithm.

For example, the requirement "find the largest element of an array" still lacks information: can the array be empty, can it be null, what if all numbers are negative, does the function modify the array? A specification clarifies those points before writing code.

- **Precondition:** what must hold at the start of execution for the algorithm to be obligated to guarantee a normal result.
- **Postcondition:** what must hold when the algorithm completes normally, assuming the precondition is satisfied.
- **Invalid case:** an input or state that violates the published contract; appropriate detection and response must be specified.

In the context of models and specifications, the precondition is commonly denoted P, the algorithm A, and the postcondition Q. A Hoare triple is written **{P} A {Q}**: if P holds at the start and A terminates normally, then Q must hold. This expresses partial correctness; to achieve total correctness, one must also prove that A terminates for all inputs satisfying P.

## 2. Writing Necessary and Sufficient Preconditions

Preconditions define the **valid input domain**. They can refer to data types, value domains, structures, data ordering, relationships between multiple parameters, and system state.

Examples for different problems:

| Algorithm | Meaningful Precondition |
| --- | --- |
| Find the maximum value of an integer array | Array is non-null and has at least one element |
| Binary search on an array | Array is non-null and sorted in ascending (nondecreasing) order; an empty array may still be valid |
| Divide two integers | Divisor is nonzero; overflow possibilities must be specified separately |
| Access element at position i | Array is non-null, 0 ≤ i < array length |

A good precondition must be **specific, verifiable or guaranteeable by the caller**, and no stronger than what the algorithm truly needs. For instance, a function finding the maximum value does not need to require a sorted array; adding that requirement unnecessarily restricts users.

Two ways of enforcing a contract should be distinguished:

1. **Checking at the function boundary:** such as checking null or empty array in O(1) cost, then throwing a clear exception.
2. **Requiring the caller to guarantee it:** such as a sorted array for binary search. Scanning to confirm order takes O(n); if scanned on every search, total time per call is no longer O(log n). One can choose an API that validates inputs at a data-preparation step, or explicitly document the condition that the core API relies upon.

Not every condition needs to be checked on every call. However, if it is not checked, the documentation must clearly state the caller's responsibility and **promise no specific result** when the condition is violated.

## 3. Writing Verifiable Postconditions

Postconditions describe the result precisely enough to distinguish a correct solution from a wrong one. They typically include:

- **Return value:** faithful to the mathematical properties of the problem, even when multiple valid answers exist.
- **State after execution:** whether input data is modified and which structures remain unchanged.
- **Relationship between input and output:** whether the result belongs to the original dataset, satisfies index bounds, or preserves order.
- **Not-found case:** returning a sentinel value, an optional type, or throwing an exception according to the specific contract.

For example, for a max function taking a valid integer array, one can state:

- Return value r equals **an element in the input array**.
- For every element x in the array, **r ≥ x**.
- The contents and order of the array elements **do not change**.

These conditions are stronger than the vague statement "returns a large number." With all-negative data, the result is still the largest among the negative numbers; one cannot arbitrarily return 0.

The postcondition of the normal execution path differs from the **exception contract**. If an input is invalid, the function may throw a specified exception; in that case, it must not be evaluated against a normal return value that does not exist.

## 4. Java 17+ Example: Specification and Implementation of max

**Contract of max(values):**

- Precondition for normal result: values is non-null and values.length > 0.
- Normal postcondition: returns the largest element of values; the array is not modified.
- Invalid input: values is null or has length 0; throws IllegalArgumentException with a distinct message for each case.
- Complexity: O(n) time, O(1) auxiliary space, where n is the number of elements.

Save the following program as **MaxContractDemo.java**:

~~~java
import java.util.Arrays;

public class MaxContractDemo {
    public static int max(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }
        if (values.length == 0) {
            throw new IllegalArgumentException("values must not be empty");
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
        int[] a = {-3, 7, 2, 7};
        System.out.println("max = " + max(a));
        System.out.println("unchanged = " + Arrays.equals(a, new int[]{-3, 7, 2, 7}));

        try {
            max(new int[0]);
        } catch (IllegalArgumentException ex) {
            System.out.println("empty: " + ex.getMessage());
        }

        try {
            max(null);
        } catch (IllegalArgumentException ex) {
            System.out.println("null: " + ex.getMessage());
        }
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac MaxContractDemo.java
java MaxContractDemo
~~~

Standard output:

~~~text
max = 7
unchanged = true
empty: values must not be empty
null: values must not be null
~~~

**Correctness explanation:** after receiving valid data, variable best is initialized to the first element. At the start of each iteration with index i (1 ≤ i < n), the **loop invariant** is "best equals the maximum value of the slice values[0..i-1]." Each step additionally compares values[i] and updates best if needed, so the invariant is maintained. When the loop ends, best is the maximum value of the whole array. Elements are only read, never assigned into values, so data immutability is also preserved.

The loop iterates finitely from i = 1 to n - 1 and therefore terminates; together with the invariant, this forms the basis for explaining total correctness of the example. The null check must precede accessing values.length; otherwise a NullPointerException outside the intended contract would occur.

## 5. Distinguishing Invalid Inputs from Valid Edge Cases

**Edge/boundary cases** lie at the edge of the valid domain; **invalid cases** lie outside that domain. Never equate a "not found" result with bad data.

| Call or Scenario | Classification | Behavior per Contract |
| --- | --- | --- |
| max([5]) | Valid, smallest in size | Returns 5 |
| max([-8, -2, -11]) | Valid, all negative numbers | Returns -2 |
| max([7, 7, 7]) | Valid, duplicate elements | Returns 7 |
| max(null) | Invalid | IllegalArgumentException |
| max([]) | Invalid | IllegalArgumentException |
| Binary search in sorted array without key | Valid | Returns specified "not found" indicator |
| Binary search on unsorted array | Precondition violation | Must reject or result is unguaranteed, depending on API |

Specifications can vary by problem: an empty array is **invalid** for max because there is no maximum element, yet it **can be valid** for binary search because there is certainly no matching element. Do not infer universal rules from data type names alone.

For arithmetic operations, clearly state value domains and overflow handling. For example, int addition in Java can overflow under 32-bit integer semantics; if the postcondition requires an exact mathematical sum, use long when the domain permits or Math.addExact to detect overflow, instead of silently treating an overflowed result as correct.

## 6. Binary Search Specification Example

Suppose binarySearch(a, target) searches an int array sorted in ascending, nondecreasing order:

**P (precondition):** a is non-null; for every i from 1 to a.length - 1, a[i - 1] ≤ a[i]. The array is not required to have elements.

**Q (postcondition upon returning r):**

- Either r = -1 and there **does not exist** a valid index j such that a[j] = target.
- Or 0 ≤ r < a.length and a[r] = target.
- Array a remains unchanged.
- If duplicates exist, any matching index is accepted, unless the problem explicitly asks for the "first/last position."

For a valid empty array, r = -1. For an unsorted array, a standard binary search implementation may miss the element even if it exists; therefore Q cannot be asserted if P is not satisfied. When implementing binary search with int indices, computing mid = low + (high - low) / 2 avoids overflow risks from adding low + high.

The core point is that **preconditions define when postconditions are guaranteed**; returning -1 is part of the postcondition for valid inputs with no result, not evidence of an input error.

## 7. Choosing a Policy for Handling Invalid Cases

Several common policies exist; choose consistently and publish clearly in the API:

1. **Throw an exception:** suitable when execution cannot continue with that input. For invalid argument data in Java, IllegalArgumentException is typically appropriate; null can also use NullPointerException via Objects.requireNonNull if the contract specifies so.
2. **Return a type representing absence:** such as OptionalInt for a search that may yield no result; this should be reserved for **not found despite valid input**, not used to mask invalid call errors.
3. **Return a status code / structured result type:** useful when failure is a common business branch and the caller needs to distinguish multiple error kinds.
4. **Require a precondition without runtime checking:** useful when checking is expensive; must explicitly state that violating inputs fall outside the algorithm's result guarantees. Java still has concrete runtime behavior depending on the code, but that behavior does not automatically become an API promise.

Do not use Java's assert as the sole validation mechanism for public inputs: assertions are often disabled during normal execution. Also avoid catching every exception and returning a default value easily mistaken for a valid result.

## 8. From Specification to Tests and Proofs

You can follow this sequence:

1. **Define the data domain:** inputs, sizes, ordering, value bounds, and nullability.
2. **Write P before code:** conditions that must hold for the problem to have a defined answer.
3. **Write a strong enough Q:** constraints on return value, completeness of result, and post-execution state.
4. **Specify errors:** what is rejected, via exceptions or strongly typed results; separate them from valid not-found cases.
5. **Reason about correctness:** find loop invariants/inductive relations and termination conditions; check cases with multiple answers.
6. **Generate tests from P and Q:** at least one normal case, valid boundaries, invalid input classes, and postcondition properties.

Suggested test table for max:

| Group | Data | Expected |
| --- | --- | --- |
| Single element | [42] | 42 |
| Negative numbers | [-5, -2, -9] | -2 |
| Duplicate maximum | [4, 9, 9, 1] | 9 |
| int type boundaries | [Integer.MIN_VALUE, Integer.MAX_VALUE] | Integer.MAX_VALUE |
| Empty array | [] | IllegalArgumentException |
| null reference | null | IllegalArgumentException |
| Data preservation | Any valid array | Array contents after call equal contents before call |

Properties can be tested instead of just comparing a few examples: for every valid array, the result must be an existing element, not smaller than any element, and the array must remain unchanged. Automated testing helps find bugs but does not replace proofs when high reliability is required.

## 9. Common Mistakes

- **Specifications missing hidden preconditions:** using binary search while forgetting to state "sorted."
- **Vague postconditions:** writing only "returns the right position" without defining not-found, valid index, or duplicate elements.
- **Equating error data with valid results:** using -1 for both "not found" and "bad input," making it hard for callers to determine the cause.
- **Omitting state effects:** the function mutates the array while documentation implicitly assumes the input is preserved.
- **Checks that alter complexity:** scanning the whole array to confirm sortedness on every search while still advertising O(log n) for the entire API.
- **Not testing boundary values:** all-negative numbers, single-element arrays, repeated elements, max/min int values, and potentially overflowing arithmetic.
- **Confusing invariants with postconditions:** an invariant must hold at defined points throughout the loop; a postcondition speaks about the state at termination.

**Practice exercise:** specify a function returning the **first** occurrence index of target in an ascending array. Besides a being non-null and sorted, the postcondition must add: if r ≥ 0 is returned then a[r] = target and **every j < r differs from target**; if -1 is returned then target does not exist. This "first" condition is precisely why a binary search implementation returning an arbitrary duplicate index does not fully satisfy the specification.

**Key takeaway:** clearly state **P (when calling is allowed), Q (what is guaranteed), and the policy for inputs violating P** before choosing a data structure or optimizing an algorithm. An algorithm that works on a few examples is not necessarily faithful to its contract.
