# Decision, Search, Counting, and Optimization Problems

When hearing "solve this problem", we immediately think of finding one answer. Yet in computer science, even when using the **same data and same validity rules**, a user may ask for four very different kinds of results: **does a solution exist**, **give me one solution**, **how many solutions exist**, or **what is the best solution**. These are respectively **decision**, **search**, **counting**, and **optimization** problems.

Distinguishing these four problem types helps specify requirements accurately before choosing algorithms and data structures. It also clarifies what must be proven, tested, stored, and computed. A question needing only a "yes/no" answer can be solved by stopping as soon as one valid option is found; a question asking "how many options" cannot stop early if an exact count is needed.

## Learning Objectives

After studying this lesson, you can:

1. Identify the four problem types by **output type** and success criteria.
2. Write specifications for inputs, feasible solution set, outputs, and verification conditions for each type.
3. Turn the same real-world scenario into four different computational questions.
4. Design an enumeration algorithm, explaining its correctness and termination.
5. Distinguish the cost of finding one solution, counting all solutions, and proving optimality; recognize the limits of exhaustive search.
6. Relate these problem types to database queries, networks, graph algorithms, and software systems.

## 1. Common Ground: Data, Candidates, and Feasibility Rules

Before asking which type a question belongs to, define a **problem instance** (the concrete input dataset), a **candidate solution**, and **feasibility constraints**.

Example: a club has a budget of **9 units** to select equipment items for learning activities:

| Item | ID | Cost | Utility value |
| --- | :---: | ---: | ---: |
| Document kit | A | 3 | 4 |
| Tool kit | B | 4 | 5 |
| Projector | C | 5 | 7 |
| Camera | D | 6 | 8 |

Conventions of this example:

- Each item may be selected **at most once**; choosing zero items is permitted.
- Costs and values are non-negative integers measured on their respective uniform scales.
- A set of items is **feasible** if its total cost **does not exceed 9**.
- The value of a set equals the sum of values of items in it; e.g., set {A, D} has cost 3 + 6 = 9 and value 4 + 8 = 12.
- Items have distinct IDs; **selection order does not create a new candidate**. {A, D} and {D, A} are the same set.
- When a quality threshold is needed, set **T = 12**: an option qualifies if it is both within budget and has value at least 12.

Each candidate is a **subset** of {A, B, C, D}; four items yield 2⁴ = 16 subsets, including the empty set. Specifying "each item at most once" and "order does not matter" is essential: if repetition were allowed or order mattered, the number of candidates would differ.

### Common Notation

With n items, let I = {1, 2, …, n}; each item i has cost cᵢ and value vᵢ. A candidate S is a subset of I.

- **Cost:** cost(S) = sum of cᵢ for i in S.
- **Value:** value(S) = sum of vᵢ for i in S.
- **Feasible solution set:** F = {S ⊆ I | cost(S) ≤ B}, where B is the budget.
- **Threshold-qualifying set:** Q = {S ∈ F | value(S) ≥ T}.

In this example B = 9 and T = 12. This notation lets us ask four different questions about the **same F and Q** without reinventing rules each time.

## 2. Decision Problems: Does a Qualifying Solution Exist?

A **decision problem** asks whether a proposition is true or false. The output belongs to {Yes, No}, commonly represented as a Boolean (true/false).

Specification of the example:

> **Input:** items with costs and values, budget B = 9, threshold T = 12. **Question:** does there exist a set S with total cost ≤ 9 and total value ≥ 12? **Output:** Yes or No.

In concise logic: **∃ S ∈ F such that value(S) ≥ T?**

**Answer: Yes**, because {A, D} has total cost 9 and total value 12. For a decision problem, exhibiting that option serves as a **witness for Yes**. The requester only needs existence, so the algorithm can halt immediately upon finding any threshold-meeting option.

Conversely, to answer **No with certainty**, there must be a reason why no feasible option meets the threshold. Testing a few cases without finding an answer does not prove non-existence; the algorithm must search the entire relevant space or use a method whose correctness has been reasoned through.

**Other examples:** "Is there a path between two servers in a network graph?", "Does a conflict-free shift schedule exist?", "Does the database contain at least one record matching the filter?" All require a binary answer.

## 3. Search Problems: Exhibit One Solution

A **search problem** asks to output **one concrete object** satisfying the conditions, or report that none exists. Unlike a decision problem, merely saying "Yes" is insufficient.

Specification:

> Find a set S such that cost(S) ≤ 9 and value(S) ≥ 12. If multiple options exist, any one may be returned; if none exist, return "does not exist."

**One valid answer:** {A, D}. In addition, {B, C} is also valid: cost 4 + 5 = 9, value 5 + 7 = 12. Because the specification specifies no preference between them, both are right answers.

Distinguish **finding one** from **listing all**:

- **Find one solution:** may stop as soon as a suitable option is found.
- **Enumerate all solutions:** must output every qualifying option. This is a different output requirement, potentially costing much more time and memory than finding one.
- **Find an optimal solution:** must prove no better option exists; this is already an optimization problem, not merely finding one feasible solution.

To verify a search result, check two conditions on the returned set: total cost ≤ B and total value ≥ T. However, if the algorithm reports "does not exist", examine the **completeness** of the method, not merely the validity of a single witness.

## 4. Counting Problems: How Many Qualifying Solutions Exist?

A **counting problem** asks for the **number** of distinct options satisfying the conditions. The result is a non-negative integer.

Specification:

> How many distinct sets S satisfy cost(S) ≤ 9 and value(S) ≥ 12?

Concise notation: **|Q|**, the size of the set of threshold-qualifying solutions.

With the given data:

| Option | Total cost | Total value | Meets threshold? |
| --- | ---: | ---: | :---: |
| {A, D} | 9 | 12 | Yes |
| {B, C} | 9 | 12 | Yes |

Other sets either have total value below 12 within budget or exceed the budget. Therefore **the count is 2**.

Interpretation notes:

- **Do not count orderings:** {A, D} and {D, A} count as one option.
- **Do not count infeasible solutions:** {A, B, C} has value 16 yet cost 12, so it is excluded.
- **Counting threshold-qualifying options** differs from **counting all budget-feasible options** and differs from **counting options achieving the optimal value**. The three counts can produce different numbers.
- Counts can become huge, requiring wide integer types depending on the programming language and problem scale.

Knowing **at least one** option exists is weaker information than knowing **exactly how many**. A decision solver that stops upon seeing one option cannot produce an exact count.

## 5. Optimization Problems: Which Option Is Best?

An **optimization problem** asks to achieve the **best** objective value among feasible options—typically **minimum** or **maximum**. It always requires specifying **constraints**, the **objective function**, and how ties are handled.

Specification of the example:

> Among all sets S with cost(S) ≤ 9, choose one with the **largest total value**.

Notation: **max {value(S) | S ∈ F}**; if the option itself is also required, return an S attaining that maximum value.

**The optimal value is 12.** Both {A, D} and {B, C} achieve 12 with cost 9. Thus an optimal solution can be {A, D}; if the specification asks to list **all** optimal options, return both.

In this optimization version, **T is not a mandatory input condition**: the algorithm must find the best value under budget B. If the problem adds a threshold T, that threshold can be used to ask "is the optimal value at least T?", turning it into a decision question.

### "Best" Must Be Defined Precisely

If a user says "pick the most suitable bundle" without specifying criteria, you cannot design the right algorithm yet. Different objectives yield different outcomes:

| Phrasing | Actual problem |
| --- | --- |
| "Find a kit with total value at least 12 within budget" | Search for one qualifying option |
| "Find the kit with highest value within budget" | Maximize value |
| "Among kits achieving value at least 12, pick the cheapest" | Minimize cost subject to value constraint |
| "Among highest-value kits, pick the one with fewest items" | Optimization with a tie-breaking rule |

"Optimal" does not vaguely mean fast or pretty. An algorithm might return a **good feasible option** without having proven it is the **best option**. Distinguish **approximate/heuristic solutions** from **exact optimal solutions**.

## 6. Comparing the Four Problem Types on the Same Data

| Problem type | Question | Output type | Result on example |
| --- | --- | --- | --- |
| Decision | Does a set with cost ≤ 9 and value ≥ 12 exist? | Boolean | Yes |
| Search | Return one such set | One option or does not exist | {A, D} |
| Counting | How many such sets exist? | Non-negative integer | 2 |
| Optimization | What is the maximum value with cost ≤ 9, and which set achieves it? | Optimal value, optionally with solution | 12, e.g., {A, D} |

The difference lies in the **output requirement**, not necessarily the data. The same purchasing problem can be any of the four types, depending on which question the user genuinely wants answered.

### Logical Relationships Between Types

Given set Q as defined:

- **Counting → Decision:** if |Q| is known exactly, checking |Q| > 0 reveals whether a qualifying solution exists.
- **Search → Confirming Yes:** one verified valid option proves "Yes"; concluding "No" is trustworthy only if the search method is complete.
- **Optimization → Decision:** knowing optimal value V*, the decision problem with threshold T answers Yes precisely when V* ≥ T, assuming F is non-empty.
- **Decision ↔ Search:** for some problem families, repeatedly invoking a decision procedure on further constrained inputs can reconstruct a solution; this requires suitable structure and proof, and cannot be applied mechanically to every problem.
- **Knowing a solution exists reveals neither the count nor the best solution.** A single arbitrary solution is insufficient to determine |Q| or V*.

These are **informational or algorithmic-reduction relationships**, not claims that the computational cost of all four types is always equal.

## 7. From Specification to Exhaustive Search Algorithm

A direct approach for small instances is **enumerating all subsets** of n items and checking each subset's total cost and value. Each item is either included or excluded, giving 2ⁿ subsets.

### Unified Pseudocode

~~~text
INPUT: list of n items, budget B, threshold T
REQUIREMENT: B ≥ 0; costs and values are non-negative integers

QUALIFYING_COUNT ← 0
FIRST_SOLUTION ← none
BEST_VALUE ← -1
BEST_SUBSET ← none

FOR EACH subset S of items:
    IF cost(S) > B:
        SKIP subset S

    IF value(S) ≥ T:
        QUALIFYING_COUNT ← QUALIFYING_COUNT + 1
        IF FIRST_SOLUTION is none:
            FIRST_SOLUTION ← S

    IF value(S) > BEST_VALUE:
        BEST_VALUE ← value(S)
        BEST_SUBSET ← S

DECISION ← (QUALIFYING_COUNT > 0)
SEARCH ← FIRST_SOLUTION
COUNT ← QUALIFYING_COUNT
OPTIMAL ← (BEST_VALUE, BEST_SUBSET)
~~~

The combined routine above computes all four outputs in **one traversal** to highlight their relationships. If only decision or search is needed, it can stop early after the first threshold-qualifying option. If **exact counting** or **exact optimization via exhaustive search** is needed, it must keep examining candidates that could affect the outcome.

### Flowchart for Processing One Candidate

~~~mermaid
flowchart TD
    A["Generate subset S"] --> B["Compute cost(S), value(S)"]
    B --> C{"cost(S) ≤ B?"}
    C -- "No" --> D["Skip S"]
    C -- "Yes" --> E{"value(S) ≥ T?"}
    E -- "Yes" --> F["Increment counter; save first solution if needed"]
    E -- "No" --> G["Do not increment counter"]
    F --> H{"value(S) better than current best value?"}
    G --> H
    H -- "Yes" --> I["Update best subset"]
    H -- "No" --> J["Keep best subset"]
    I --> K["Consider next subset"]
    J --> K
    D --> K
~~~

Note that the flowchart updates the optimum for **every** option with cost ≤ B, even if it has not reached T. That is required by budget-constrained optimization, rather than optimizing only among threshold-qualifying options.

## 8. Standalone Readable and Runnable Python Example

The code below uses lists and combinations to generate each subset exactly once. It computes all four outputs so differences are easy to observe. On small data, this approach is straightforward to verify by hand.

~~~python
from itertools import combinations


items = [
    {"id": "A", "cost": 3, "value": 4},
    {"id": "B", "cost": 4, "value": 5},
    {"id": "C", "cost": 5, "value": 7},
    {"id": "D", "cost": 6, "value": 8},
]

budget = 9
threshold = 12

# Qualifying solutions; retained for illustration.
qualifying = []

# Empty set is feasible when budget is non-negative.
best_value = -1
best_subset = []

for size in range(len(items) + 1):
    for subset in combinations(items, size):
        cost = sum(item["cost"] for item in subset)
        value = sum(item["value"] for item in subset)

        if cost > budget:
            continue

        ids = [item["id"] for item in subset]

        if value >= threshold:
            qualifying.append(ids)

        if value > best_value:
            best_value = value
            best_subset = ids

decision = len(qualifying) > 0
search_result = qualifying[0] if qualifying else None
count_result = len(qualifying)

print("Decision:", decision)       # True
print("Search:", search_result)      # ['A', 'D']
print("Count:", count_result)        # 2
print("Optimal:", best_value, best_subset)  # 12 ['A', 'D']
~~~

**Why this output?** `combinations` generates sets by size from 0 to n in declared item order. Among qualifying sets, {A, D} appears before {B, C}, so it is stored as the first search result. During optimization, the program updates only when finding a **strictly greater** value (`>`), so it also retains {A, D} upon encountering {B, C} with the same value 12.

When a real application needs all tied optimal solutions or a tie-breaking rule (lower cost, fewer items, ID order...), **put that rule into the specification and comparison logic**. Do not accidentally rely on a library's generation order.

**Input data note:** the example assumes unique item IDs, valid numbers, and non-negative budget. Service code must validate those assumptions at the data-entry boundary. In some languages, integer sums and large counters can also overflow fixed-width types; Python supports arbitrary-precision integers, avoiding ordinary fixed-width integer overflow.

## 9. Why Is the Algorithm Correct and When Does It Terminate?

### 9.1. Termination

For a finite set of n items, the algorithm generates exactly 2ⁿ subsets. Each subset is processed with a finite number of additions and comparisons; no step spawns new items. Hence the algorithm terminates.

### 9.2. Correctness of Each Output

- **Decision:** output is Yes if and only if the counter exceeds 0. The counter increments only when a subset satisfies both budget and threshold, and every subset is examined, so no witness is missed.
- **Search:** any saved option is verified valid before appending to `qualifying`. If none exist, the list is empty and search returns `None`; this absence is reliable because all subsets were checked.
- **Counting:** each subset appears exactly once and is counted once when qualifying; hence the count equals the number of distinct qualifying subsets.
- **Optimization:** `best_value` updates only for options with cost ≤ B and value strictly exceeding the best seen so far. After checking all subsets, no feasible option has value greater than `best_value`; `best_subset` attains that exact value.

A useful **loop invariant**: after processing the first k subsets, the counter equals the number of qualifying subsets among those k subsets; `best_value` equals the maximum value among feasible subsets seen so far, or -1 if none seen yet. The invariant holds at initialization; each iteration preserves it; at k = 2ⁿ, the conclusions above follow.

The empty set has cost 0 and value 0, so when B ≥ 0 there is always **at least one feasible option** for optimization in this model. Changing the model to "must pick at least one item" requires handling the case where no feasible option exists.

### 9.3. Verifying the Algorithm Differs from Verifying the Specification

Code can match the model yet still solve the **wrong real need** if users wanted "must include item C", "multiple copies of each item allowed", "non-additive values", or "budget measured in a different unit." Those must be clarified at the specification step before modifying the algorithm.

## 10. Testing the Four Result Types

A good test suite includes standard cases, edge cases, cases with no qualifying solution, and special output rules.

| Scenario | Decision | Search | Count | Optimization |
| --- | --- | --- | --- | --- |
| Sample data, B = 9, T = 12 | Yes | {A, D} or {B, C} | 2 | Value 12 |
| Sample data, B = 9, T = 13 | No | None | 0 | Still value 12 |
| Sample data, B = 0, T = 1 | No | None | 0 | Value 0, empty set |
| Sample data, B = 0, T = 0 | Yes | Empty set | 1 | Value 0, empty set |
| No items, B = 9, T = 1 | No | None | 0 | Value 0, empty set |
| Only A, B = 3, T = 4 | Yes | {A} | 1 | Value 4 |

In the row B = 0, T = 0, the empty set counts as an option because the example **permits selecting nothing**. This is an edge case easily missed if a developer assumes "selecting nothing" means "no solution."

Expectations can be turned into tests, for example for Section 8's program:

~~~python
assert decision is True
assert search_result in (["A", "D"], ["B", "C"])
assert count_result == 2
assert best_value == 12
assert best_subset in (["A", "D"], ["B", "C"])
~~~

These assertions are **presented for practice**; having code in documentation does not mean it was run in a project environment. In implementation, also test missing fields, negative/wrong-type numbers, duplicate IDs, inconsistent units, and tie-breaking rules if present.

### Testable General Properties

Beyond comparing against one fixed example, general properties help catch bugs:

1. **Count–decision consistency:** decision is Yes if and only if count > 0.
2. **Search validity:** if a set S is returned, cost(S) ≤ B and value(S) ≥ T.
3. **Optimization upper-bounds all feasible solutions:** value(S) ≤ V* for all S in F.
4. **Raising threshold cannot increase solution count:** holding data and B fixed, if T rises, the number of qualifying subsets does not increase.
5. **Raising budget cannot decrease optimal value:** holding data fixed, if B rises, the feasible set can only expand.

These properties support property-based testing. Property 3 alone is hard to verify from a few examples; it requires a correct optimizer, a proven upper bound, or exhaustive checking.

## 11. Complexity: Why Does Output Type Affect Cost?

With n items, all 2ⁿ subsets must be considered. Implementing via `combinations` and `sum` recomputes cost/value per subset, taking up to O(n) work per subset. Thus:

- **Worst-case time:** O(n × 2ⁿ).
- **Memory of the illustrative program:** besides the items, `qualifying` may store up to O(n × 2ⁿ) item-ID entries if many subsets qualify; a single candidate subset has at most n elements.
- **If only counting is needed:** a single counter suffices without storing `qualifying`, saving memory.
- **If only decision or finding one is needed:** early return is possible on hitting a witness, though the worst case may still inspect all 2ⁿ subsets.

| Item count n | Subsets 2ⁿ |
| ---: | ---: |
| 4 | 16 |
| 10 | 1,024 |
| 20 | 1,048,576 |
| 30 | 1,073,741,824 |

This is why exhaustive enumeration suits teaching, test oracles, or very small datasets; for large n, deeper problem structure must be exploited.

### 11.1. Dynamic Programming for the 0/1 Optimization Variant

When costs are **non-negative integers** and budget B is small enough, maximizing value within budget can use **dynamic programming**. Let `dp[b]` be the maximum value achievable with budget at most b after processing prior items. When considering an item with cost c and value v, update downward from b = B down to c:

~~~text
dp[0..B] ← all 0s

FOR EACH item (cost c, value v):
    FOR b FROM B DOWN TO c:
        dp[b] ← max(dp[b], dp[b - c] + v)

OPTIMAL_VALUE ← dp[B]
~~~

Iterating downward in budget prevents reusing the same item multiple times in one update pass. Time is **O(nB)** and memory is **O(B)** if only the optimal value is needed; reconstructing selected items requires storing extra tracking info or backtracking appropriately.

**Important note:** O(nB) is **pseudo-polynomial**: B is a numeric value, whereas B's binary representation length grows only as log₂B. Hence O(nB) does not guarantee polynomial time in input size when B is huge. Dynamic programming also does not automatically yield the count of threshold-qualifying subsets; **exact counting** requires designing appropriate states and summing counts.

### 11.2. Why You Cannot Guess Difficulty from Question Type Alone

Decision, search, counting, and optimization **do not inherently have** fixed complexities. Difficulty also depends on data structures, constraints, and input representation. For example:

- On a **sorted** list, deciding whether a number appears and finding its index can both use binary search in O(log n) comparisons.
- In an **unweighted** graph, shortest path between two vertices can be found by breadth-first search in O(V + E), for V vertices and E edges.
- In combinatorial problems with interdependent choices, exact search or counting can grow very rapidly with input size.

Being able to **verify a search solution fast** does not mean **finding one fast**. Likewise, checking a feasible option does not prove it optimal: better options must be ruled out.

## 12. The Same Four Questions in Graphs, Networks, and Databases

### 12.1. Computer Networks and Paths

View a network as a **graph**: servers are vertices, links are edges. Suppose we want to travel from server S to server T:

| Type | Question |
| --- | --- |
| Decision | Does a path exist from S to T? |
| Search | Return one concrete path from S to T |
| Counting | How many **simple paths** (no repeated vertices) exist from S to T? |
| Optimization | Which path has the smallest total latency? |

In the counting problem, the "simple path" condition is vital: if loops are allowed and the graph has cycles, the number of **walks** can be infinite. Defining what object is counted is an indispensable part of the specification.

For shortest paths, specify edge weights: latency, hop count, or cost? Suitable algorithms depend on weight types and data limits. A path with the fewest edges need not have the lowest total latency if edge latencies differ.

### 12.2. Database Queries

Suppose an `orders` table has `id`, `customer_id`, and `total`, and we care about a customer's orders of at least 1,000,000 VND.

~~~sql
-- Decision: does a matching record exist?
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE customer_id = 42 AND total >= 1000000
);

-- Search: return one concrete record.
SELECT id, total
FROM orders
WHERE customer_id = 42 AND total >= 1000000
ORDER BY id
LIMIT 1;

-- Counting: number of matching records.
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42 AND total >= 1000000;

-- Value optimization: largest order total matching filter.
SELECT MAX(total)
FROM orders
WHERE customer_id = 42 AND total >= 1000000;
~~~

These illustrative SQL examples follow common syntax supporting `EXISTS` and `LIMIT`; Boolean types and display depend on the DBMS. **`MAX(total)`** returns only the largest value, not uniquely identifying a record when ties occur. To fetch one order with the largest `total`, use **`ORDER BY total DESC, id ASC LIMIT 1`** to make tie-breaking deterministic.

In real systems, **index** design, data distribution, table size, transactions, and network affect query duration. Never equate fewer SQL lines with a guaranteed faster algorithm. The database query optimizer may choose different execution plans.

### 12.3. Real-World Problems Need Clear Constraints

An employee shift-scheduling system might ask:

- Does a schedule exist violating no minimum rest periods? (Decision)
- Output one valid schedule for the manager to review. (Search)
- How many valid schedules exist for this week? (Counting)
- Which valid schedule minimizes cost or best balances workload? (Optimization)

If "fairness" has no metric, the optimization problem is underspecified. Designers must clarify goals, data, and priorities before encoding rules.

## 13. Common Mistakes When Identifying and Specifying Problems

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Asking only "find the answer" | Unclear whether Boolean, one solution, count, or optimal solution is needed | Explicitly state the **output type** |
| Confusing "one solution exists" with "how many solutions" | Stops early and undercounts | Separate decision from exact counting |
| Counting orderings when order is meaningless | Same set gets counted multiple times | Define when two candidates count as distinct |
| Counting infeasible options | Wrong count | Enforce all constraints before counting |
| Calling the first solution found "optimal" | No proof nothing better exists | Prove optimality or label it a feasible solution |
| Ignoring optimal ties | Two runs may return different options | Specify all optimal solutions or a tie-breaking rule |
| Failing to specify whether empty set is valid | Fails on zero-budget boundary | State convention right in the specification |
| Assuming runtime depends only on question type | Picks method unsuited to large data | Analyze input size and problem structure |
| Confusing objective value with optimal object | Returns 12 when user wants the item list | Return both value and candidate when requested |

## 14. Applied Exercises

### Exercise 1 — Identifying Problem Types

Classify the following requests:

1. "Is there at least one bus route from point A to B?"
2. "Give me a bus route that can go from A to B."
3. "How many routes avoid restricted stops?"
4. "Which route takes the least expected time?"

Then identify each corresponding output as Boolean, a single object, an integer, or optimal value/solution.

### Exercise 2 — Changing the Threshold

Keep the four items and B = 9. Change T to 13. State the results of all four problem types and explain **why the optimization problem's result does not change** when threshold T is only used for the qualifying-threshold question.

### Exercise 3 — Unordered Candidates

Given three items X, Y, Z, list all 2³ subsets, including the empty set. Explain why {X, Y} and {Y, X} are not counted twice in the item-selection example.

### Exercise 4 — Verifying Optimality

Suppose a program outputs an option with value 11 under budget 9. Is checking only the cost and value of that option enough to claim "optimal"? Use the sample dataset to prove or refute.

*Hint:* Option {A, D} reaches value 12 within the same budget.

### Exercise 5 — Algorithm Analysis

An algorithm that only needs to answer "Yes/No" finds a qualifying option on the third subset. Can it stop? If an exact count is required, may it stop? Explain the difference between **best-case single-run time** and **worst-case complexity**.

### Exercise 6 — Two-Criteria Optimization

If organizers want to **maximize value**, and among highest-value options choose the one with **fewest items**, write the comparison rule between two options. Test that rule on the sample dataset; then propose how to handle ties when both value and item count are equal.

### Exercise 7 — Writing Specifications for a Real System

A learning app wants to suggest a study path of multiple lessons under a total time budget. Design one decision question, one search question, one counting question, and one optimization question. For each, state inputs, what makes a path valid, outputs, and the no-solution case.

## Key Takeaways

- **Decision** answers *yes/no*; **search** returns one solution; **counting** returns the count of distinct solutions; **optimization** returns the best value and optionally an option achieving it.
- Four questions can share the **same dataset and constraints**, yet require **different output specifications and verification criteria**.
- "A feasible solution" does not mean "an optimal solution"; a witness for "Yes" does not prove "No" or exact count accuracy.
- Agree on when options count as distinct, whether order matters, whether the empty set is valid, and what to do when multiple optimal solutions tie.
- Enumerating all subsets gives an understandable, exact solution on small data, but cost can grow as 2ⁿ; data structures, dynamic programming, and specialized algorithms can improve performance when the problem has suitable structure.
- In real applications, data models, algorithms, operating systems, networks, and databases all affect output quality and response time.

**Self-check question:** If a user says "find the best way to pick items within budget", what must you clarify to tell whether this is a search or optimization problem, and what evidence shows the result achieves the exact goal they need?
