# Choosing Small Examples, Counterexamples, and Boundary Cases

When designing an algorithm, a seemingly plausible idea is not guaranteed to work on every input. Three simple yet powerful thinking tools are **small examples**, **counterexamples**, and **boundary cases**. They help clarify specifications, reveal invariants, expose false assumptions, and build targeted test suites before tackling large inputs.

This lesson belongs to **Models and Specifications**: to pick meaningful examples, you must first understand **which inputs the problem permits**, **how correct outputs are defined**, and **which conditions the algorithm relies on**. Data cannot be called a "counterexample" without showing which specific claim it refutes.

## 1. Three Concepts and Their Distinct Roles

### Small Example
A valid input with few enough elements to write out all intermediate states by hand and trace the algorithm step by step. Small examples are used to **understand mechanics**, build intuition, and identify conditions that must be maintained. Passing a few small examples is only experimental evidence, not a proof that the algorithm works for all inputs.

### Counterexample
An input that **satisfies all assumptions of a claim** yet makes that claim false. **A single valid counterexample** suffices to refute a universal statement like "this algorithm is always optimal" or "this loop always returns the first position."

For instance, to refute the claim "always picking the largest coin first uses the fewest coins for any coin system containing 1," choose denominations {1, 3, 4} and target amount 6:
- Greedy picks 4 + 1 + 1: **3 coins**.
- Plan 3 + 3: **2 coins**.
- All stated assumptions hold (positive denominations and coin 1 present), yet the greedy result is suboptimal. Thus the general claim is false.

A counterexample does **not** prove every greedy approach fails; it only refutes the specific claim over the specific input domain.

### Boundary Case (Edge Case)
An input at or right on the edge of the valid domain: empty array if permitted, single element, min/max values, duplicates, first/last index, zero queries, zero-length interval, single-vertex graph, etc. Boundary cases commonly expose bugs in loop termination, closed vs. half-open interval mismatches, missing empty-state handling, or numeric overflow.

One input can simultaneously be a **small example**, a **boundary case**, and a **counterexample** for a faulty implementation. For example, array [5] querying the insertion index of 6 is a single-element boundary case that also refutes a binary search variant with an incorrect right bound.

## 2. Specification Is the Starting Point

Before choosing test data, write down clearly:

1. **Input domain and preconditions:** data types, sizes, bounds, and guaranteed properties such as "sorted array."
2. **Required output and postconditions:** which predicate defines a correct output?
3. **Conventions:** 0-based vs. 1-based indexing, intervals [l, r] vs. [l, r), directed vs. undirected graphs, whether duplicates are allowed, and how missing values are represented.
4. **Behavior for out-of-domain inputs:** rejected, error thrown, or no guarantee? Inputs outside the valid domain are not automatically counterexamples.

Running example for this lesson: **lower_bound** on an integer array sorted in **nondecreasing** order.

**Input:** array a of n elements, possibly empty; a[0] ≤ a[1] ≤ ... ≤ a[n−1]; an integer x.

**Output:** the smallest index i in [0, n) such that a[i] ≥ x; if none exists, return n. Written concisely:

~~~text
i = min({j | 0 <= j < n and a[j] >= x}) if the set is nonempty,
i = n if no such j exists.
~~~

An easily testable postcondition is:
- 0 ≤ i ≤ n.
- Every j < i satisfies a[j] < x.
- Every j with i ≤ j < n satisfies a[j] ≥ x.

Example: a = [1, 2, 2, 4], x = 2 → i = 1. Returning 2 just because it also holds value 2 is **wrong**: the specification asks for the **first position**. For x = 5, the right answer is 4 (equal to n); that is a valid output value, not an access to a[4].

Stating the specification before testing avoids testing the wrong requirement. A function finding "any position equal to x" differs from lower_bound even though both may return identical outputs on duplicate-free data.

## 3. How to Choose Truly Useful Small Examples

A good example does not need to resemble production data. It should **expose the key decision** of the algorithm while staying small enough to trace by hand.

### 3.1. Pick Just Enough Elements
- n = 0 or n = 1 to inspect initialization, stopping conditions, and default values.
- n = 2 or n = 3 to create left/right branches, comparisons, or conflicting choices.
- n = 4 or n = 5 when observing two loop iterations, two greedy choices, or duplicates.

The example binary search on [1, 2, 2, 4] with x = 2 suffices to show the issue of **keeping the first position**; an array of thousands of elements would be harder to explain without shedding further light on the bug's essence.

### 3.2. Vary One Factor at a Time
Keep the algorithm and most of the input fixed while varying one aspect in turn:
- x from smaller than all elements → equal to an element → between two values → larger than all elements.
- Array from distinct → containing duplicates → all equal.
- Size from 0 → 1 → 2 → a few elements.

Controlled variation helps pinpoint why behavior changes. If a test simultaneously alters size, ordering, value signs, and query count, isolating the cause of failure becomes difficult.

### 3.3. Record Intermediate States
For lower_bound, set l = 0, r = n and maintain the candidate interval **[l, r)**. Trace [1, 2, 2, 4], x = 2:

| Step | l | r | mid | a[mid] | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| Init | 0 | 4 | – | – | Candidate interval [0, 4) |
| 1 | 0 | 4 | 2 | 2 | a[mid] ≥ x so r = 2 |
| 2 | 0 | 2 | 1 | 2 | a[mid] ≥ x so r = 1 |
| 3 | 0 | 1 | 0 | 1 | a[mid] < x so l = 1 |
| Done | 1 | 1 | – | – | Return 1 |

At each step, discard positions from the candidate interval that definitely cannot be the answer. Recording states verifies the invariant argument rather than observing only the final value.

## 4. Crafting Counterexamples to Test a Claim

Systematic method:

1. **Write a testable claim:** "always picking the locally best choice is optimal," "duplicates can be ignored without affecting the result," "updating the right bound this way still finds the first element."
2. **List all assumptions that must hold:** is the input sorted? nonnegative? are duplicates allowed? can intervals touch at endpoints?
3. **Target hidden assumptions:** does the algorithm rely on monotonicity, an exchange property, or ignore duplicates and ordering?
4. **Construct a small competing configuration:** 2–4 elements usually suffice to make two competing strategies yield different results.
5. **Compute the true answer independently:** enumerate small plans or use a simple, clearly correct solution; never use the suspect algorithm's output as ground truth.
6. **Shrink/minimize:** try dropping elements, reducing values, or shortening steps while preserving the failure and valid input conditions.
7. **Document what was refuted:** the input, expected answer, buggy method's answer, and violated assumption.

### 4.1. Counterexamples for Greedy Choices

Making 6 units with denominations {1, 3, 4} as in Section 1. Choosing the largest fitting coin produces a valid solution, yet not the minimum coin count. The idea fails because one large choice now can block two smaller choices that combine better.

If someone claims "picking the interval with the **earliest start time** always yields the maximum number of non-overlapping intervals," consider the half-open intervals:
- A = [1, 4)
- B = [2, 3)
- C = [3, 5)

Earliest start picks A, blocking both B and C, getting **1 interval**. Picking B and C gives **2 intervals** because [2, 3) and [3, 5) do not overlap. This counterexample tests the **half-open** interval assumption accurately. If the problem used closed intervals and treated endpoint contact as a conflict, you would need to recheck whether B and C are compatible before citing this counterexample.

A counterexample to one strategy **does not automatically prove** an alternative solution. After refuting "earliest start," claiming "earliest finish" is optimal still requires a separate proof via an exchange argument.

### 4.2. Counterexample for a Binary Search Condition

A plausible-looking implementation of lower_bound uses:

~~~text
if a[mid] <= x:
    l = mid + 1
else:
    r = mid
~~~

This condition finds the **first position with value > x**, i.e., upper_bound, rather than lower_bound. Small array a = [2, 2], x = 2:
- Correct result per lower_bound specification: **0**.
- Variant using ≤: **2**.

This counterexample is more effective than hundreds of random duplicate-free values because it directly targets the boundary between **<** and **≤**.

Another mistake is initializing r = n − 1 while keeping the rest of an algorithm proved on the half-open interval [l, r). With a = [5], x = 6, the loop condition l < r is false immediately and returns 0, whereas the correct answer is 1. That is a mismatch in candidate-interval convention.

## 5. Selecting Boundary Cases by Specification, Not Intuition

"Boundary" does not mean only the largest number. Consider **boundaries of the valid domain**, **comparison boundaries**, and **state boundaries**.

| Scenario Group | Sample Input for lower_bound | Correct Result | Bug Commonly Exposed |
| --- | --- | ---: | --- |
| Empty, if allowed | a = [], x = 7 | 0 | Reading a[0], invalid division or mid |
| Single element, equal to x | a = [5], x = 5 | 0 | Using ≤ instead of < |
| Single element, greater than x | a = [5], x = 4 | 0 | Wrong search branch |
| Single element, less than x | a = [5], x = 6 | 1 | Initializing r = n − 1 |
| Repeated values | a = [2, 2], x = 2 | 0 | Returning an arbitrary position instead of the first |
| All equal | a = [3, 3, 3], x = 3 | 0 | Mishandling duplicate runs |
| x smaller than all values | a = [2, 4], x = 1 | 0 | Failing to insert at front |
| x between two values | a = [1, 4], x = 3 | 1 | Confusing exact match with insertion index |
| x larger than all values | a = [2, 4], x = 7 | 2 | Returning n − 1 instead of n |
| Contains negative numbers | a = [-3, -1, 2], x = -2 | 1 | Wrong assumption that all values ≥ 0 |

The negative values in the last row are not special to search logic, yet they expose implementations accidentally assuming nonnegative data. An **unsorted** array is not a valid boundary case of the specification above; it violates the precondition and should be tested in an input-validation branch if the API specifies handling malformed inputs.

### Types of Boundaries to Consider in Other Problems

- **Size:** 0, 1, 2, maximum allowed; lengths equal to and right next to the limit.
- **Values:** 0, ±1, negatives, extremes, huge differences, sums near int or long overflow thresholds.
- **Relations:** two equal elements, all equal, already sorted ascending/descending, touching intervals, identical vertices, zero edges, parallel edges if permitted.
- **Structure:** single-node tree, chain-like skewed tree, disconnected graph, cycles, isolated vertices, multiple connected components.
- **Operations:** zero queries, one query, updating first/last element, deleting the sole element, repeated queries, updating then querying the same position.
- **Indices:** start 0, end n − 1, insertion position n; interval [l, r) with l = r (empty), l = 0, r = n. When n = 0, index n − 1 is invalid.
- **Special constraints:** if a problem guarantees n ≥ 1, do not use n = 0 as a counterexample against an algorithm required only on n ≥ 1. If negatives are forbidden, a negative sample does not refute the algorithm.

For integers in Java, watch for **overflow in intermediate arithmetic**. For example, to compute the midpoint of an index range, use l + (r − l) / 2 instead of (l + r) / 2 when l + r risks exceeding int bounds; with nonnegative 0 ≤ l ≤ r ≤ n, the first formula keeps intermediate values in range.

## 6. Choosing an Independent Reference Oracle

An example helps verify only if you know the **expected output** from a source more trustworthy than the implementation under test. Several ways exist to build an oracle:

**Compute directly from definition.** For lower_bound, scan left to right until the first element ≥ x; if reaching the end, return n. This takes O(n) yet is simple and easy to cross-check against O(log n) binary search.

**Exhaustively check plans on small data.** For subset selection, partitioning, scheduling, or coin change, test all valid plans when n is small and pick the best. Slow speed is irrelevant on small inputs; avoid depending on the same greedy reasoning under suspicion.

**Verify properties that must always hold.** For lower_bound, besides comparing with an oracle, verify i ∈ [0, n], all elements before i are < x, and all elements from i onward are ≥ x. For path results, verify consecutive vertices follow valid edges and total weight matches; for sorting results, verify nondecreasing order **and** multiset preservation of elements.

**Metamorphic testing (relation-preserving transformations).** When full answers are unknown beforehand, use relationships between inputs: adding the same constant to all elements and x (without overflow) does not change the lower_bound index; appending an element larger than all existing elements does not change query results for x less than or equal to the old maximum. These relations supplement tests but must themselves be proved from the specification.

**Two independent implementations (differential testing).** Compare an optimized solution against a simple one. If both share the same design flaw, matching outputs can still be wrong; therefore add invariants and hand-derived examples.

## 7. Java 17 Program: Boundary Examples and Small Exhaustive Testing

The following program implements correct lower_bound on a nondecreasingly sorted array along with a linear-scan oracle. It prints three small examples, then generates **all nondecreasing arrays** of length 0 to 4 with values in {-1, 0, 1}. For each array, the program tests 5 target values x from -2 to 2.

~~~java
import java.util.Arrays;

public class SmallCaseCounterexampleDemo {
    private static long checked = 0;

    static int lowerBound(int[] a, int x) {
        int left = 0;
        int right = a.length; // Candidate interval [left, right)

        while (left < right) {
            int mid = left + (right - left) / 2;
            if (a[mid] < x) {
                left = mid + 1;
            } else {
                right = mid;
            }
        }
        return left;
    }

    static int linearReference(int[] a, int x) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] >= x) {
                return i;
            }
        }
        return a.length;
    }

    static void checkAllTargets(int[] a) {
        for (int x = -2; x <= 2; x++) {
            int expected = linearReference(a, x);
            int actual = lowerBound(a, x);
            if (expected != actual) {
                throw new AssertionError(
                    "a=" + Arrays.toString(a)
                    + ", x=" + x
                    + ", expected=" + expected
                    + ", actual=" + actual
                );
            }
            checked++;
        }
    }

    // Digits 0, 1, 2 map to values -1, 0, 1.
    // Starting each position at the previous digit guarantees nondecreasing order.
    static void enumerateSorted(int[] a, int index, int minDigit) {
        if (index == a.length) {
            checkAllTargets(a);
            return;
        }
        for (int digit = minDigit; digit <= 2; digit++) {
            a[index] = digit - 1;
            enumerateSorted(a, index + 1, digit);
        }
    }

    public static void main(String[] args) {
        System.out.println("case1=" + lowerBound(new int[]{1, 2, 2, 4}, 2));
        System.out.println("case2=" + lowerBound(new int[]{2, 2}, 2));
        System.out.println("case3=" + lowerBound(new int[]{}, 7));

        for (int n = 0; n <= 4; n++) {
            enumerateSorted(new int[n], 0, 0);
        }
        System.out.println("checked=" + checked);
    }
}
~~~

Save as **SmallCaseCounterexampleDemo.java** and run:

~~~bash
javac SmallCaseCounterexampleDemo.java
java SmallCaseCounterexampleDemo
~~~

**Exact output:**

~~~text
case1=1
case2=0
case3=0
checked=175
~~~

**Explaining the number 175.** There are C(n + 2, 2) nondecreasing arrays of length n over the 3 values {-1, 0, 1}, which for n = 0, 1, 2, 3, 4 are 1, 3, 6, 10, 15 arrays respectively. Total **35 arrays**, each tested with **5 values of x**, giving 35 × 5 = **175 comparisons**. The empty array is also generated and tested 5 times.

**Why does the implementation work?** In lowerBound, the key invariant is that no position before left can be the answer (those positions hold values < x), and every position from right onward satisfies value ≥ x if still within the array. Each iteration removes at least one position from the candidate interval [left, right), so the loop halts. When left = right, this position is the first boundary between elements < x and ≥ x (or n if no element is ≥ x).

**Testing limitations:** 175 cases cover only tiny arrays over three values and five queries. Exhaustive testing on that finite domain **does not prove** correctness for all sizes, all int values, or all environments. Invariant and termination reasoning provide the general proof. Changing the if line to a[mid] <= x causes comparisons against the oracle to fail on arrays containing elements equal to x.

## 8. Practical Workflow When Proposing or Fixing an Algorithm

A short workflow to apply before writing a complete solution:

1. **Rewrite the specification in words and symbols.** Define input domain, conventions, and postconditions; separate valid inputs from invalid ones.
2. **Pick the smallest normal example showing the mechanism.** Compute the answer by hand before running the algorithm; step through and record key states.
3. **Identify "most error-prone spots."** `<` vs. `≤`, order vs. multiset, nonexistence cases, two competing local choices, cycles, negative values/overflow?
4. **Pick boundaries hugging those conditions.** Test sizes 0/1/2, values right at, just below, and just above thresholds, duplicates, start/end, and n when not found.
5. **Seek counterexamples to suspect hypotheses.** Enumerate small configurations or craft adversarial inputs, then shrink failing inputs to an easily understandable size.
6. **Use an independent oracle.** Compare against linear scan, brute force, or a simple executable specification; add invariant checks and metamorphic relations.
7. **Fix the root cause, not just the failing sample.** When discovering a[mid] <= x is wrong, fix the condition to reflect the postcondition instead of special-casing [2, 2].
8. **Prove and analyze.** Examples guide proofs, counterexamples eliminate false leads; invariants, termination arguments, and complexity analysis complete a justified solution.
9. **Save failing inputs as regression tests.** After fixing a bug, keep the example that broke the program to prevent regressions during later edits.

You can maintain a test table with **case name, assumption/branch tested, input, expected output, and source of expectation**. Each case should have a clear purpose; adding hundreds of nearly identical datasets is usually worth less than one counterexample hitting a false assumption.

## 9. Common Misconceptions

- **"Passing sample examples means the algorithm is right."** False: sample examples check only a few cases and do not cover the entire input domain.
- **"Larger inputs find bugs more easily."** Not necessarily: boundary bugs often appear immediately at n = 0, 1, or 2.
- **"Every input causing an error is a counterexample."** If an input violates a precondition, it tests invalid-data handling rather than refuting the solution on the valid domain.
- **"Counterexamples must be very complicated."** On the contrary, small counterexamples clarify the false claim and its root cause.
- **"Two programs giving the same output are both right."** They might share a flawed assumption; you need a trustworthy oracle or independent invariant properties.
- **"The right answer is always an array value."** For lower_bound, the answer is an **index**, which can equal n; for other problems, output can be a set, path, schedule, or optimal plan.
- **"Small exhaustive testing is a proof."** It proves consistency only over the finite domain enumerated; it does not replace a general proof.
- **"One counterexample refutes an entire family of methods."** It refutes only the claim tested; for instance, failure of one greedy rule does not invalidate all greedy algorithms.

## 10. Self-Practice

**Exercise 1 — find a small counterexample.** A student writes binary search with condition a[mid] <= x to find the first position ≥ x. Provide a sorted array of at most two elements where the program fails, stating both the right answer and the buggy code's answer. *Reference hint:* a = [2, 2], x = 2; lower_bound gives 0, while the variant above gives 2.

**Exercise 2 — determine valid domain.** The specification states the array has at least one element. Can [] be used to refute a solution that does not handle empty arrays? *Answer:* No; [] violates the precondition. One may propose extending the specification to support empty arrays, which is a new requirement.

**Exercise 3 — distinguish counterexample from proof.** For half-open intervals A = [1, 4), B = [2, 3), C = [3, 5), compare "pick earliest start" with a better plan. *Answer:* Picking A yields only 1, whereas picking B and C yields 2; this refutes optimality of the earliest-start rule. It is not sufficient to prove another rule is always optimal.

**Exercise 4 — design a boundary test suite.** Write at least six cases for lower_bound covering empty, single element, duplicates, x smaller than min, x larger than max, and x between two values; write expected answers from the **definition**, not from code output. Also check the postconditions on index bounds and both sides of the insertion position.

## Key Takeaway

**Small examples** clarify mechanics; **counterexamples** refute false claims; **boundary cases** probe the limits of specification and implementation. These three tools work best when grounded in clear **preconditions, postconditions, and invariants**. Choose test data purposefully, derive expected outputs independently, minimize failures to explain root causes, and use proofs to generalize conclusions beyond the executed tests.
