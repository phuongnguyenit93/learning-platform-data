# Distinguishing Any Solution from All Solutions

## 1. Why Must This Be Distinguished Right in the Specification?

An algorithmic problem may have multiple valid answers. The request "find a solution" and the request "find all solutions," although sharing the same validity conditions, require **different outputs, correctness criteria, and search strategies**. Misinterpreting the quantifiers "one" and "all" can lead a program to return a valid answer that still fails the problem statement.

Notation:
- \(x\): input data; \(Y(x)\): domain of candidates that may be considered.
- \(Valid(x,y)\): predicate checking whether candidate \(y\) satisfies all constraints of input \(x\).
- \(S(x)=\{y\in Y(x)\mid Valid(x,y)\}\): the **solution set** of the problem.

The two fundamental output contracts are:

**Find any solution:** return one \(y\in S(x)\), or report **no solution exists** when \(S(x)=\varnothing\). "Any" means there is no need to pick the best solution or one with a specific ordering, as long as it satisfies the condition; the algorithm must still be able to prove a "none exists" report when nothing is found.

**Find all solutions:** return the complete \(S(x)\), containing no invalid candidates, missing no solutions, and containing no duplicates under the specified solution-equivalence rule. If no solution exists, the output is an empty set/list.

Do not equate these two requirements with **decision** problems ("does a solution exist?"), **counting** problems ("how many solutions exist?"), or **optimization** problems ("which solution has minimum cost / maximum benefit?"). An arbitrary solution is not necessarily optimal; a count of solutions does not replace the list of solutions.

## 2. Differences in Contract and Correctness Conditions

| Criterion | Any Solution | All Solutions |
|---|---|---|
| Output when solvable | One valid solution | Every valid solution |
| Output when unsolvable | Clear signal: Optional.empty, null per contract, or a dedicated result type | Empty set/list |
| Correctness | Returned solution must be valid; unsolvable report must be accurate | Every solution must be valid (**soundness**) and every valid solution must appear (**completeness**) |
| Duplicates | No duplication issue in a single result | Must clarify when two solutions count as identical and avoid listing duplicates |
| Early stopping | Can stop immediately upon finding one solution | Must generally explore the entire relevant search space, unless a proof guarantees all have been collected |
| Output size | Usually one structure sized for a single solution | Can grow with solution count, even exponentially |
| Ordering | Not required unless specified | Not required if treated as a set; if ordering is required, it must be enforced |

A "find one" algorithm is incomplete if it tries only a few possibilities and returns "none" upon failure. To conclude unsolvability, it must examine all necessary cases or have a sound elimination argument. Conversely, a "find all" algorithm that returns immediately on the first solution is wrong due to **missing solutions**, even though that single solution is completely valid.

## 3. What the Specification Must State Clearly

1. **What counts as one solution?** Define the answer structure and \(Valid\) check: e.g., index set, path, variable assignment, permutation, or schedule.
2. **Search domain and constraints:** Is the input finite or infinite? May elements be reused? Are there constraints on length, values, sum, or uniqueness?
3. **Distinguishing solutions:** Are two paths with different orders considered the same solution? Are two elements with the same value at different positions distinct? If the problem says "subset," \(\{2,3\}\) and \(\{3,2\}\) are the same set.
4. **Result format:** Return one solution, a list of all solutions, a counter, an iterator, or emit each solution via callback? When unsolvable, how is it represented?
5. **Ordering and limits:** Must output be lexicographically or ascendingly sorted? Are there time/memory limits or a cap of at most \(k\) solutions? "At most \(k\) solutions" is a distinct requirement, no longer synonymous with "all."
6. **Acceptance criteria:** For "one," verify the solution belongs to \(S(x)\), and if reporting none then \(S(x)\) must be empty. For "all," compare the **entire solution set** accurately after normalizing representation and order if order does not matter.

If \(S(x)\) is infinite, finishing a finite list of "all solutions" is generally impossible. In that case, the specification must add a finite domain, a length bound, a rule-based description, or a lazy generation mechanism. Never silently turn "all" into "the first few solutions."

## 4. Running Example: Subset Sum

**Input:** an array of **distinct** positive integers and a target \(T\ge 0\).

**One solution:** select some elements, each **at most once**, such that their sum equals \(T\). Selection order does not create a new solution. In this example, we preserve array appearance order for a uniform representation.

For array [2, 3, 5, 7] and \(T=10\), the solution set is:
- [2, 3, 5], because \(2+3+5=10\).
- [3, 7], because \(3+7=10\).

Therefore:
- "Find **a** subset" allows returning **[2, 3, 5]** *or* **[3, 7]**.
- "Find **all** subsets" requires returning all of **[[2, 3, 5], [3, 7]]**; if order is unspecified, the two solutions may appear in either order.
- For \(T=1\), there is no solution: find-any returns "none"; find-all returns **[]**.
- For \(T=0\), **the empty subset is a valid solution**: find-any returns one subset **[]**, whereas find-all returns **[[]]**. Clearly distinguish **[]** (no solutions in the list) from **[[]]** (a list with one solution, which is the empty subset).

In this problem, each position has only two choices: **include** or **skip**. These two branches form a binary search tree. We use the same state model for both requirements but different stopping conditions.

## 5. Standalone Java 17+ Example

Save the code as **AnyVsAllSolutions.java**:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

public final class AnyVsAllSolutions {
    private AnyVsAllSolutions() {
    }

    // Returns one subset summing to target, or Optional.empty().
    public static Optional<List<Integer>> findAny(int[] values, int target) {
        validate(values, target);
        List<Integer> path = new ArrayList<>();
        if (searchAny(values, 0, target, path)) {
            return Optional.of(List.copyOf(path));
        }
        return Optional.empty();
    }

    // Returns all subsets summing to target.
    public static List<List<Integer>> findAll(int[] values, int target) {
        validate(values, target);
        List<List<Integer>> answers = new ArrayList<>();
        searchAll(values, 0, target, new ArrayList<>(), answers);
        return answers;
    }

    private static boolean searchAny(
            int[] values, int index, int remaining, List<Integer> path) {
        if (remaining < 0) {
            return false;
        }
        if (index == values.length) {
            return remaining == 0;
        }

        path.add(values[index]); // Include branch.
        if (searchAny(values, index + 1, remaining - values[index], path)) {
            return true; // Found: keep path and stop immediately.
        }
        path.remove(path.size() - 1); // Undo if include branch fails.

        return searchAny(values, index + 1, remaining, path); // Skip branch.
    }

    private static void searchAll(
            int[] values, int index, int remaining,
            List<Integer> path, List<List<Integer>> answers) {
        if (remaining < 0) {
            return;
        }
        if (index == values.length) {
            if (remaining == 0) {
                answers.add(List.copyOf(path)); // Snapshot a copy of the solution.
            }
            return;
        }

        path.add(values[index]); // Include branch.
        searchAll(values, index + 1, remaining - values[index], path, answers);
        path.remove(path.size() - 1); // Backtrack.
        searchAll(values, index + 1, remaining, path, answers); // Skip branch.
    }

    private static void validate(int[] values, int target) {
        if (values == null || target < 0) {
            throw new IllegalArgumentException("Array must be non-null; target >= 0");
        }
        Set<Integer> seen = new HashSet<>();
        for (int value : values) {
            if (value <= 0 || !seen.add(value)) {
                throw new IllegalArgumentException(
                        "Elements must be positive and distinct");
            }
        }
    }

    public static void main(String[] args) {
        int[] values = {2, 3, 5, 7};
        System.out.println("One solution for sum 10: "
                + findAny(values, 10).map(Object::toString).orElse("none"));
        System.out.println("All solutions for sum 10: " + findAll(values, 10));
        System.out.println("One solution for sum 1: "
                + findAny(values, 1).map(Object::toString).orElse("none"));
        System.out.println("All solutions for sum 1: " + findAll(values, 1));
        System.out.println("One solution for sum 0: "
                + findAny(values, 0).map(Object::toString).orElse("none"));
        System.out.println("All solutions for sum 0: " + findAll(values, 0));
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac AnyVsAllSolutions.java
java AnyVsAllSolutions
~~~

Standard output of the program:

~~~text
One solution for sum 10: [2, 3, 5]
All solutions for sum 10: [[2, 3, 5], [3, 7]]
One solution for sum 1: none
All solutions for sum 1: []
One solution for sum 0: []
All solutions for sum 0: [[]]
~~~

**Mechanism explanation:** Both recursive procedures carry state (index, remaining, path), where index is the next undecided position, remaining is the remaining sum needed, and path holds the selected elements. Trying the include branch first causes the program to find [2, 3, 5] before [3, 7]. **searchAny** uses a boolean return value to signal discovery: when true, outer calls return immediately without removing from path holding the solution. **searchAll** must not stop at the first solution; it copies path into answers, undoes the choice, and continues exploring the other branch. Adding the path object directly without copying would cause subsequent backtracking steps to mutate previously stored solutions.

Pruning when remaining < 0 here **is valid only because every element is positive**: subsequent choices cannot decrease the sum. If negative numbers or element reuse were allowed, you would have to re-examine the solution domain, termination conditions, cycle avoidance, and pruning validity. The sample code actively rejects 0, negative numbers, and duplicate values to uphold the stated contract.

## 6. Why Are Both Algorithms Correct?

**State invariant:** Before each call at index = i, path is a subset of the first i elements, each chosen at most once; remaining = target − sum(path).

- **Soundness:** Solutions are recorded only when all elements have been considered and remaining = 0. Because the invariant holds, sum(path) equals target. Since each position is decided once, no element is chosen twice.
- **Completeness of findAll:** Every subset corresponds uniquely to a binary include/skip sequence over n positions. searchAll explores both branches at each position, except remaining < 0 branches which definitely cannot yield a solution with positive numbers. Hence every solution reaches a recorded leaf.
- **No duplicates:** With distinct input values and each position decided once, two distinct include/skip sequences cannot produce the same value set.
- **Correctness of findAny:** It returns a solution only upon reaching a valid leaf. If it returns Optional.empty(), all necessary branches failed, so no solution exists. Stopping immediately at the first solution matches the "any solution" requirement.
- **Termination:** Each recursive call increments index by 1; maximum depth is n and no infinite branch exists.

Note: Completeness is a requirement of **find all**, yet **find one** must also search thoroughly when concluding *no solution*. The two concepts differ only in when they are allowed to stop after finding at least one solution.

## 7. Time Cost, Memory, and Output Scale

Let n be the number of elements and k be the number of solutions found. The include/skip tree has at most \(2^n\) leaves and \(O(2^n)\) nodes.

- **findAny:** Best case may stop after one successful branch; however, worst case or unsolvable cases still require \(O(2^n)\) time. Call stack and path need \(O(n)\) auxiliary space, plus a copy of one solution of size at most n.
- **findAll:** Time \(O(2^n + k\cdot n)\), covering tree traversal and copying each solution; memory \(O(n+k\cdot n)\) when holding all solutions in a list. Even with distinct positive elements, k can still be very large. You cannot expect an algorithm to always run faster than the size of the output it must produce.
- **Streaming solution generation:** If holding all solutions simultaneously is unnecessary, a callback/iterator can emit each solution and release result storage. This reduces output memory yet **does not eliminate enumeration time**: every solution must still be generated.

In certain problem classes, constraints and specialized algorithms allow stronger pruning or finding one solution faster. Do not infer from this that every "find one" problem is easy; complexity depends on the specific problem, input, and algorithm. When a problem demands "all" and the solution count is huge, publish resource limits or agree on an output interface; never silently return a partial list and call it complete.

## 8. Testing Against the Exact Requirement Without Accidental Order Dependence

| Input | Any Solution Requirement | All Solutions Requirement |
|---|---|---|
| [2,3,5,7], T=10 | [2,3,5] **or** [3,7] | Both solutions, no duplicates |
| [2,3,5,7], T=1 | None | [] |
| [2,3,5,7], T=0 | [] is a valid solution | [[]] |
| Empty array, T=0 | [] is a valid solution | [[]] |
| Empty array, T=5 | None | [] |

When testing **findAny**, do not force the result to equal one specific answer if the contract permits multiple solutions: verify the sum, constraints, unsolvable handling, and uniqueness of chosen elements. When testing **findAll**, normalize solutions under the problem's equivalence rule and compare the **expected solution set**, rather than merely checking that emitted solutions are valid. For example, returning only [2,3,5] when T=10 passes a "every output is valid" check while **failing completeness**.

## 9. Common Mistakes and Fixes

1. **Returning on the first solution in a "find all" problem:** Drops remaining solutions. Fix by recording and backtracking to continue exploring branches capable of yielding solutions.
2. **Confusing "no solution" with "empty solution":** With target sum 0, [] can be a genuine solution. Use distinct representations like Optional.empty() vs. Optional.of([]), or [] vs. [[]] for lists of all solutions.
3. **Counting permutations as distinct solutions:** If a solution is a subset, [2,3] and [3,2] are not two solutions. Lock down equivalence rules and use ascending index order or canonicalization.
4. **Failing to copy state when saving all solutions:** Sharing the same mutated path list across backtracking corrupts stored results. Use List.copyOf(path) or new ArrayList<>(path).
5. **Pruning with assumptions absent from the problem:** Checking remaining < 0 is valid only in the positive-number example. For other data, re-prove the pruning condition.
6. **Saying "none" after insufficient search:** Failure of one branch, one heuristic, or a timeout does not prove unsolvability. If stopping due to resources, use a separate status such as "undetermined/incomplete."
7. **Confusing all solutions with optimal solutions or first k solutions:** Each requirement has its own contract, stopping condition, and tests.

**Self-check question:** For a scheduling problem with three valid schedules, is a function returning only the first schedule correct when the problem asks for "any schedule"? **Yes**, provided that schedule satisfies all constraints. Is it correct when the problem asks for "all valid schedules"? **No**, because two schedules are omitted. This is the distinction that must be turned into concrete verification conditions right in the specification before choosing an algorithm.
