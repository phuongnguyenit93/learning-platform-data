# Counterexamples and How to Refute a Universal Claim

Suppose a developer claims: "This search algorithm always returns the right result." Testing it on 10, 100, or 10,000 inputs and getting the right result every time may increase our confidence, yet **still does not prove the word "always"**. Finding just one input within the problem's scope where the algorithm produces the wrong result suffices to refute that claim.

Such an input is called a **counterexample**. Counterexamples are a very powerful tool in *logic and reasoning*: instead of having to inspect infinitely many cases to refute a "for all" claim, we sometimes need only a single well-defined, verifiable case that actually makes the statement false.

In computer science fundamentals, counterexample reasoning appears when evaluating algorithms, finding program bugs, checking specifications, uncovering issues in data structures, database queries, or behavior when multiple network requests occur concurrently. This lesson moves from natural language to logical notation, then practices constructing, verifying, and minimizing counterexamples.

## 1. Distinguishing a Universal Claim from an Individual Example

Consider these statements:

1. "Every even integer is divisible by 2."
2. "Every prime number is odd."
3. "There is a prime number that is even."
4. "This sorting algorithm works correctly on every integer array."

Statement 1 is true by the definition of even numbers. Statement 2 is **false**, because 2 is an even prime. Statement 3 is **true**, also witnessed by 2. Statement 4 is a broad claim: to conclude it is true, we must clarify what "works correctly" means and use appropriate reasoning, rather than relying on a few successful runs.

We must distinguish two types of claims:

| Statement Type | Logical Form | What Is Needed to Prove | What Suffices to Refute |
| --- | --- | --- | --- |
| **Universal**: "every", "always", "any" | `\forall x\in D,\ P(x)` | Prove `P(x)` for an arbitrary `x` in domain `D` | Find one `a\in D` such that `P(a)` is false |
| **Existential**: "at least one", "sometimes" | `\exists x\in D,\ P(x)` | Exhibit one `a\in D` such that `P(a)` is true | Prove `P(x)` is false for every `x\in D` |

**The domain of discourse `D` determines whether a counterexample is valid.** If the statement is "every prime number greater than 2 is odd", the number 2 is **not** a counterexample because it does not belong to the domain "primes greater than 2".

When reading a statement that looks obvious, ask: "Where are words like **every**, **always**, **never**, **there exists**, **at least one** hiding? What is the domain of objects being discussed?"

## 2. Logical Rule: Negating a Universal Claim

A counterexample is not a guessing trick; it stems from the quantifier negation rule:

\[
\neg(\forall x\in D,\ P(x))
\quad\Longleftrightarrow\quad
\exists x\in D,\ \neg P(x).
\]

Read in words: "Not all `x` have property `P`" is equivalent to "There exists at least one `x` that does not have property `P`".

For the existential quantifier:

\[
\neg(\exists x\in D,\ P(x))
\quad\Longleftrightarrow\quad
\forall x\in D,\ \neg P(x).
\]

Read in words: "There exists no `x` having property `P`" is equivalent to "Every `x` does not have property `P`".

### Mathematical Example

**Claim:** "Every integer `n` satisfies `n^2>n`."

**Correct negation:** "There exists an integer `n` such that `n^2\le n`."

**Counterexample:** `n=0`, because `0^2=0` and `0\not>0`. `n=1` is also a counterexample: `1^2=1`.

Just one of the two numbers suffices for refutation. Listing more counterexamples may help understand the failure pattern, yet is not a logical requirement.

### Do Not Negate Wrongly

A common mistake:

- Claim: "Every student has submitted the assignment."
- **Wrong** negation: "No student has submitted the assignment."
- **Correct** negation: "At least one student has not submitted the assignment."

"Someone has not submitted" and "nobody submitted" differ vastly. A counterexample aims to prove **there is one failing case**, not to assert that all remaining cases fail too.

## 3. What Requirements Must a Counterexample Satisfy?

A convincing counterexample usually has four parts:

1. **Target claim:** record the exact statement under review, including scope and assumptions.
2. **Concrete object:** supply a specific number, structure, input, or event sequence.
3. **Validity check:** verify the object lies in the domain and satisfies the statement's preconditions.
4. **Proof of violation:** compute, execute, or reason to show that the required conclusion **does not hold**.

Example:

> **Claim:** For every natural number `n`, if `n` is divisible by 4 then `n` is odd.
>
> **Counterexample:** Choose `n=4`. It is a natural number and divisible by 4 (condition holds), yet 4 is even (conclusion fails). Thus the claim is false.

In particular, a counterexample is invalid if it **violates the claim's own assumptions**. For instance, you cannot use an unsorted list to refute the correctness of binary search when the algorithm commits to correctness only on sorted lists.

### Three-Question Checklist

When you have a candidate counterexample, check:

- **Is it in the domain?** Are data type, length, bounds, format, and context right?
- **Does the antecedent hold?** If the statement has the form "if `A` then `B`", the example must make `A` true.
- **Does the conclusion fail?** Show the failure via concrete calculation, observed output, or reasoning.

If any of the three questions is unconfirmed, you may only have a **suspicion** or an **out-of-spec case**, not yet a valid counterexample.

## 4. How Is a Conditional Claim "If A Then B" Refuted?

Many software rules take the form of an implication:

\[
A\Rightarrow B.
\]

In propositional logic, it is false only when **`A` is true yet `B` is false**.

| `A` | `B` | `A\Rightarrow B` | Can it refute the claim? |
| --- | --- | --- | --- |
| True | True | True | No |
| True | False | **False** | **Yes** |
| False | True | True | No |
| False | False | True | No |

Negation of an implication:

\[
\neg(A\Rightarrow B)\quad\Longleftrightarrow\quad A\land\neg B.
\]

**Example:** "If an integer is divisible by 6, then it is divisible by 3."

This statement is true. Using 4, which is not divisible by 6, cannot serve as a counterexample even though 4 is not divisible by 3 either. Because **the antecedent is false**, that case does not refute the rule.

**Another example:** "If an array has at least two elements, the first element is always smaller than the last element." Choose `a=[5,1]`. The array has two elements so the antecedent is true; `5<1` is false. This is a valid counterexample.

In software specifications, rules are commonly written as:

\[
\forall x\in D,\quad
\mathrm{Pre}(x)\Rightarrow\mathrm{Post}(x,\mathrm{result}(x)).
\]

We must find `x\in D` such that `\mathrm{Pre}(x)` is true and `\mathrm{Post}` is false. Testing inputs outside the precondition can be useful to evaluate **error handling**, yet does not by itself refute a clearly scoped guarantee.

## 5. A Counterexample Is Not a Universal Proof

There is a fundamental asymmetry:

- One valid **failing** case can refute "all cases hold".
- Many **passing** cases still do not prove "all cases hold", if the domain is too large or infinite.

For example, consider the conjecture:

\[
\forall n\in\mathbb N,\quad n^2+n+41\ \text{is prime}.
\]

Testing small values `n=0,1,2,\ldots` produces many prime numbers. However, for `n=41`:

\[
41^2+41+41
=41(41+1+1)
=41\times43,
\]

which is **composite**. Just one value `n=41` suffices to refute the conjecture.

The lesson is not merely finding 41, but recognizing that **a pattern holding for many initial examples does not necessarily hold across the entire domain**.

### Evidence Comparison Table

| Type of Evidence | Conclusion That Can Be Drawn |
| --- | --- |
| One example satisfying the universal statement | Statement holds **on that example** |
| Thousands of examples satisfying the statement | Increases empirical confidence, **not** a proof for the whole domain |
| One valid counterexample | Universal statement is **false** |
| Valid mathematical proof | Statement **holds within the proven assumptions** |
| Failing program test result | Proves the program **fails on that concrete input** under the checked criterion |

For finite domains, **exhaustive checking** of all elements is possible given enough resources, yielding a conclusion for that domain. For very large or infinite domains, structural arguments such as induction, invariants, contradiction, or deduction from preconditions and definitions are usually needed.

## 6. Systematic Strategies for Finding Counterexamples

Rather than trying randomly forever, search along these directions:

### 6.1. Try Boundary Cases

Propositions about numbers, sets, and algorithms often fail at **boundaries**:

- `0`, `1`, `-1`, and minimum/maximum values of a data type.
- Empty list, one-element list, two-element list.
- Values sitting right on comparison thresholds `<`, `<=`, or `==`.
- Values near storage limits; e.g., `2^{31}-1` for 32-bit signed integers.
- Inputs consisting solely of duplicate elements.

If the code author implicitly assumed "at least one element" or "values are always distinct", these cases quickly expose bugs.

### 6.2. Try the Simplest Case with a Fault-Inducing Structure

To refute "an operation always preserves order", sometimes only two elements are needed. To refute "no cycles exist", two or three vertices with appropriate edges may suffice. **Small counterexamples** are usually much easier to verify and explain than counterexamples with thousands of records.

### 6.3. Violate an Assumption Taken for Granted

For example, a pathfinding algorithm works well on unweighted graphs yet returns wrong answers when weights differ. When suspicious, ask:

> What property is the programmer *assuming* holds, even though the specification never required it?

Commonly assumed properties include: sorted data, distinct elements, non-overflowing addition, reliable network connectivity, in-order responses, or non-concurrent operations.

### 6.4. Construct Cases Against What Is Claimed

If claiming "every greedy algorithm produces an optimal solution", try building a case where **the locally best immediate choice** blocks a globally better option. If claiming "all strings with the same character count have the same entropy", test two strings with vastly different repetition patterns.

### 6.5. Narrow the Domain and Test Small Combinations

In a system, we can generate all arrays up to length 3 with elements in `\{-1,0,1\}` and compare outputs against a reference solution. If a mismatch appears, keep the exact failing input and analyze the cause.

This is **counterexample search on a small domain**. If no failure is found, we know only that the claim holds on the tested domain; generalizing to a broader scope still requires proof or additional justification.

## 7. Algorithm Example: Why "Always Pick the Largest Coin" Can Fail

Consider making change for an amount using **as few coins as possible**. There is a greedy approach: at each step, pick the largest coin not exceeding the remaining amount.

Universal claim:

> "For every system of positive coin denominations and every changeable amount, always picking the largest usable coin yields the **fewest coins**."

This claim is **false**.

### Counterexample

Take denominations `\{1,3,4\}` and target amount `6`.

**Greedy algorithm:**

1. Pick coin 4, remaining 2.
2. Pick coin 1, remaining 1.
3. Pick coin 1, remaining 0.

Greedy result: **3 coins** `(4+1+1)`.

**Better solution:** Pick `3+3=6`, only **2 coins**.

We have verified:

- Data `\{1,3,4\}` and amount 6 belong to positive denominations, changeable thanks to coin 1.
- Greedy returns 3 coins.
- A valid solution with 2 coins exists.
- Because a solution with **fewer than 3 coins** exists, the greedy result is **suboptimal**; we do not even need to prove 2 is optimal to refute the optimality of 3 (though clearly one coin cannot make 6 here).

This is a **small, self-contained** counterexample. It refutes the claim for *all denomination systems*. It **does not** prove the greedy algorithm fails for every denomination system or every amount.

### Lesson on Algorithm Applicability Conditions

In certain coin systems, greedy can be optimal for all valid amounts. Thus one way to fix the claim is **restricting conditions**: "In a denomination system satisfying proven property X, the greedy algorithm is always optimal." To make that claim, property X must be identified and proven, not merely supported by a few passing examples.

If an exact solution is needed for any denomination system containing 1, dynamic programming can be used:

\[
dp[0]=0,\qquad
dp[a]=1+\min_{\substack{c\in C\\c\le a}}dp[a-c].
\]

With `C=\{1,3,4\}`, the recurrence gives `dp[6]=2`. In problems with tight memory limits or huge amounts, algorithm choice must also weigh complexity and data bounds.

## 8. Another Algorithm Example: Shortest Path

Suppose a directed graph has non-negative edge weights:

| Edge | Weight |
| --- | ---: |
| A → C | 10 |
| A → B | 2 |
| B → C | 2 |

Claim: "BFS always finds the path with the **smallest total weight** between two vertices."

Standard BFS (breadth-first search) minimizes **edge count** when every edge is treated as having equal cost; it does not automatically minimize arbitrary total weights.

In this example:

- Path `A\to C` has **1 edge**, total weight **10**.
- Path `A\to B\to C` has **2 edges**, total weight **4**.

BFS looking for fewest edges picks `A\to C`, yet that path is costlier than going via B. Thus the universal claim is false. The counterexample shows we **must specify what "shortest" means**: fewest edges, least time, or lowest cost?

For non-negative edge weights, Dijkstra's algorithm solves shortest paths by **total weight**, under standard assumptions. If negative edges appear, properties Dijkstra relies on no longer hold; to validate any algorithm, revisit **the preconditions of that algorithm itself**.

## 9. Counterexamples in Predicate Logic and Quantifier Order

One of the subtlest reasoning errors is **swapping quantifier order**.

Compare:

\[
\forall x\in D,\ \exists y\in E:\ R(x,y)
\]

and

\[
\exists y\in E,\ \forall x\in D:\ R(x,y).
\]

The first means: **for each `x`, one can choose a matching `y`**, and `y` may vary with `x`. The second is stronger: **there is a single `y` matching every `x`**.

Example with `D=E=\mathbb Z` and `R(x,y)` being `y>x`:

- `\forall x\in\mathbb Z,\ \exists y\in\mathbb Z:\ y>x` is **true**, because we can choose `y=x+1`.
- `\exists y\in\mathbb Z,\ \forall x\in\mathbb Z:\ y>x` is **false**, because for any chosen `y`, taking `x=y+1` makes `y>x` false.

This is a **candidate-dependent counterexample construction**: whichever `y` the other party proposes, we point to `x=y+1` to break the statement.

### Negating Multi-Quantifier Sentences

Example:

\[
\neg\left(\forall x\ \exists y:\ R(x,y)\right)
\quad\Longleftrightarrow\quad
\exists x\ \forall y:\ \neg R(x,y).
\]

In words: to refute "every user has at least one valid permission", we must find **one user** for whom **no permission** is valid; finding a single invalid permission for an arbitrary user is not enough.

When reading software requirements containing "each", "at least one", "all", "for the same", write out the quantifiers to avoid confusion.

## 10. Counterexamples in Program Testing

In software development, a universal claim is often translated into a **property**:

> "For every valid input, the program must preserve a specific relation or invariant."

Instead of checking only sample values, we check the **general relation**. For example, a correct sort function must satisfy:

1. Output is in non-decreasing order.
2. Output contains **the exact same occurrence counts for each element** as the input (no lost, added, or duplicated elements).

Checking only `result == sorted(result)` or adjacent ordering is **insufficient**: a function always returning an empty array also produces a "sorted" output, while dropping all data.

### Python Example: Catching Lost Duplicates

Consider a buggy sort function:

```python
def bad_sort(values: list[int]) -> list[int]:
    return sorted(set(values))  # Drops duplicate elements


assert bad_sort([3, 1, 2]) == [1, 2, 3]       # This example passes

# Counterexample: [2, 1, 2] must keep both 2s.
assert bad_sort([2, 1, 2]) == [1, 2, 2]       # AssertionError
```

Counterexample `[2,1,2]` suffices to refute "this function is a valid sorting algorithm for all integer lists" under the element-multiplicity preservation contract.

The test above **intentionally fails** to demonstrate a counterexample. When building automated test suites, we record this test as a regression test, fix `bad_sort`, and ensure it passes.

### Property-Based Testing

We can exhaustively generate small lists to search for a counterexample to a claim:

```python
from collections import Counter
from itertools import product


def satisfies_sort_contract(original: list[int], result: list[int]) -> bool:
    ordered = all(result[i] <= result[i + 1] for i in range(len(result) - 1))
    same_elements = Counter(original) == Counter(result)
    return ordered and same_elements


alphabet = [-1, 0, 1]

for size in range(5):  # Lists of length 0 to 4
    for values in product(alphabet, repeat=size):
        data = list(values)
        output = bad_sort(data)
        if not satisfies_sort_contract(data, output):
            print("Counterexample:", data, "->", output)
            raise SystemExit
```

This snippet searches a **small finite** domain. It will catch a counterexample involving duplicate elements. Yet if none is found, one must not declare another program correct across **all** integers and all array lengths simply because the finite test run completed.

In dedicated **property-based testing** tools, the developer specifies properties while the tool generates many inputs, finds failing cases, and usually attempts to **shrink** the input for readability. One must still judge whether the written property captures the true business intent.

## 11. Shrinking Counterexamples: From Complex Failures to Root Causes

Sometimes random testing uncovers a thousand-element array that makes a program fail. Such an example is hard to reason about because too many factors are involved. **Counterexample minimization / shrinking** helps find a simpler case that still reproduces the bug.

A practical workflow:

1. **Preserve the original failing case** so it stays reproducible.
2. **Reduce size**: try removing elements, shortening strings, dropping vertices/edges, or trimming event sequences.
3. **Reduce value magnitudes**: push numbers toward 0, 1, -1, or critical thresholds.
4. **Re-test the failure condition** after each reduction.
5. **Keep the smaller version** if it remains valid and still violates the claim.

Example of a sorting failure:

```text
Large input:
[12, 7, 12, -3, 0, 7, 4, 12]

Minimized:
[7, 7]

bad_sort([7, 7]) -> [7]
Correct behavior must preserve both elements: [7, 7].
```

The smallest counterexample for this class of bug requires at least **two equal elements**. That reveals the issue is **using a set that loses element counts**, rather than array length, sign of numbers, or complex ordering.

Note: shrinking must **preserve preconditions**. If you shrink a graph problem requiring "connected graph" into a disconnected graph, the new failing case loses its proof value.

## 12. Counterexamples from Databases: Duplicates and Missing Values

### 12.1. "Row Count Always Equals User Count"

Suppose a `logins` table records **each login event**:

| row_id | user_id |
| ---: | --- |
| 1 | U1 |
| 2 | U1 |
| 3 | U2 |

Claim: "`COUNT(*)` on the logins table returns the number of users who have logged in."

The query `SELECT COUNT(*) FROM logins` returns **3**, yet there are only **2** distinct users (`U1` and `U2`). This counterexample needs just three rows. If the goal is the number of users with at least one login, count distinct `user_id` values, e.g., `COUNT(DISTINCT user_id)` with clear `NULL`-handling rules.

Key point: **counting event rows** and **counting distinct entities** are two different questions. The counterexample exposes confusion about **the unit being counted**.

### 12.2. "SQL Equality Always Returns True or False"

In standard SQL, `NULL` represents absent/unknown information, and comparisons such as `NULL = 5` normally yield **UNKNOWN** in three-valued logic, not `FALSE` as in standard two-valued Boolean logic.

Therefore, the statement "the expression `column = 5` is always TRUE or FALSE for every row" is false if the column is nullable. A row with `column = NULL` is a candidate counterexample. If the goal is finding rows with unprovided values, use `IS NULL` per appropriate SQL semantics.

Before picking a counterexample in a database, check the **schema**, `NOT NULL` constraints, unique keys, data types, and DBMS semantics. A row violating an actual table constraint is not a valid counterexample to a claim scoped by that schema.

## 13. Counterexamples in Concurrent and Networked Systems

Not every counterexample is a number or a list. In operating systems and distributed systems, a counterexample can be **an operation interleaving** or a **temporal sequence of events**.

### 13.1. Two Processes Updating the Same Counter

Claim: "If two processes both execute `counter = counter + 1`, the final counter always increases by 2."

Suppose `counter` starts at 0 and the increment is implemented as **read value → add 1 → write value**, without synchronization protection. The following schedule can occur:

| Step | Process A | Process B | Stored Value |
| ---: | --- | --- | ---: |
| 0 | — | — | 0 |
| 1 | Read `counter=0` | — | 0 |
| 2 | — | Read `counter=0` | 0 |
| 3 | Compute `0+1=1` | — | 0 |
| 4 | — | Compute `0+1=1` | 0 |
| 5 | Write `1` | — | 1 |
| 6 | — | Write `1` | **1** |

The result increases by only **1**, whereas "always increases by 2" demands **2**. This is a counterexample demonstrating a **lost update**.

The counterexample is valid when the context allows read–write steps to **interleave** and increments are **non-atomic**. If `counter` is an atomic variable with a proper atomic increment operation, the interleaving above no longer describes the mechanism. Hence **the execution environment is part of the domain of discourse**.

### 13.2. Sending One Request Does Not Mean the Effect Happens Once

Claim: "If a user clicks the checkout button once, the server never creates two orders."

Suppose:

1. The app sends a create-order request.
2. The server creates the order successfully, yet the response is lost.
3. The app automatically retries the same payload because it received no confirmation.
4. The server treats the retry as a new request and creates another order.

Without deduplication mechanisms, this event sequence falsifies "never creates two orders". Fixing it may require an **idempotency key**, unique constraints, or querying operation status. Merely explaining "the network sometimes fails" is insufficient; a counterexample must specify a **valid sequence of events leading to two effects**.

Event-schedule counterexamples are widely used in **concurrency testing, protocol modeling, and system verification**. One can model a small state space and explore feasible orderings to find an execution trace violating an invariant, such as "never charge twice for the same request ID".

## 14. Counterexample, Proof by Contradiction, and Proof by Contrapositive

Three easily confused concepts:

| Term | Goal | Method |
| --- | --- | --- |
| **Counterexample** | Refute a universal statement | Exhibit one valid object making the statement false |
| **Proof by contradiction** | Prove a statement true | Assume the negation of what is to be proven is true; derive a contradiction |
| **Proof by contrapositive** | Prove `A\Rightarrow B` | Prove the equivalent proposition `\neg B\Rightarrow\neg A` |

For example, to prove "if `n^2` is even then `n` is even", one can prove the contrapositive: "if `n` is odd then `n^2` is odd". If `n=2k+1`, then `n^2=4k^2+4k+1`, which is odd. Thus the original proposition holds.

In that argument, an odd `n` is **not a counterexample** to the original statement; it is a case used to prove the contrapositive.

A claim refuted by a valid counterexample cannot be "rescued" by presenting a proof contradicting the counterexample's exact calculation. When that happens, recheck **the premises, domain, or reasoning steps** in the proof.

## 15. When No Counterexample Is Found, What Do We Know?

Failing to find a counterexample can have several causes:

- The claim is genuinely true, though we have not proven it yet.
- The claim is false, yet the counterexample lies outside the tested value set.
- The data generator skipped key boundary cases.
- The test suite uses a faulty or overly weak **result checker (oracle)**.
- The bug manifests only under specific timing, memory, contention, or environmental conditions.

Therefore, for a program where no bug has been found yet, the right conclusion is: "No counterexample observed across **the tested cases**", along with test scope, rather than "proven correct".

### When to Prove Instead of Continuing to Test?

If a statement concerns a deterministic algorithm, one may need to:

1. Define clear **preconditions** and **postconditions**.
2. Find a **loop invariant**: a property holding before and after each iteration.
3. Prove the invariant holds at initialization, is maintained, and entails the postcondition on exit.
4. If total correctness is required, prove the algorithm **terminates**.
5. For stateful systems, verify composition of operations and failure/concurrency cases.

Counterexamples remain useful while building proofs. When a candidate invariant fails to hold across one step, finding a **counterexample state** reveals whether the invariant is too strong, too weak, or wrong.

### Boundary Between Testing and Formal Verification

In **model checking**, a finite model of a system is explored across states or execution paths under specified assumptions. If the tool finds a path violating a property, that path is a counterexample **in the model**. If none is found, the result can prove the property holds within the checked model, though it does not by itself guarantee the model covers every aspect of real deployment.

In **static analysis**, a tool may deduce potential bugs or fail to prove a property. A "possible bug" warning is not necessarily an executable counterexample; tool assumptions and real-world feasibility must be verified.

## 16. Practical Workflow for Refuting a Claim

Use the following workflow for mathematical or programming problems:

```mermaid
flowchart TD
    A["State the claim to verify"] --> B["Identify domain, preconditions, and conclusion"]
    B --> C["Write the logical negation"]
    C --> D["Search candidates: boundaries, minimal, duplicates, anomalies"]
    D --> E{"Is candidate valid and falsifies conclusion?"}
    E -- No --> F["Adjust or seek another candidate"]
    F --> D
    E -- Yes --> G["Shrink counterexample if needed"]
    G --> H["Re-verify and record exact calculations/steps"]
    H --> I["Refute the claim within the stated scope"]
```

Presentation template:

```text
Claim:
    For all x in D, if Pre(x) then Q(x).

Negation to prove:
    There exists x in D such that Pre(x) is true and Q(x) is false.

Choose counterexample:
    x = ...

Verify domain and preconditions:
    x is in D because ...
    Pre(x) is true because ...

Verify conclusion fails:
    Q(x) is false because ...

Conclusion:
    The universal claim is false.
```

This template forces the author **not to skip preconditions**, especially when problems involve valid input ranges, API semantics, or concurrency scenarios.

## 17. Self-Assessment Exercises

Try to find the **smallest or simplest** counterexample and state the full domain, antecedent, calculations, or event sequence.

**Exercise 1 — Logical negation.** Write the negation of "Every positive integer is greater than its own square". Find a counterexample.

**Exercise 2 — Arithmetic.** Refute: "If integer `n` is divisible by 4, then `n` is divisible by 8".

**Exercise 3 — Lists.** Refute: "For every array with at least two elements, the first element is always the smallest".

**Exercise 4 — Sets.** Refute: "If `A\subseteq B` then `A=B`". Specify two sets `A` and `B`. (Here `\subseteq` allows equality.)

**Exercise 5 — Algorithms.** Given denominations `\{1,3,4\}`, find the smallest positive amount where the greedy change-making strategy "always pick the largest possible coin" fails to give the fewest coins. Explain the result.

**Exercise 6 — Quantifiers.** Is "For every user, there exists at least one lesson that user completed" equivalent to "There exists a lesson that every user completed"? Build a model with two users and two lessons to illustrate.

**Exercise 7 — Data testing.** Someone claims: "Querying `COUNT(*)` on the orders table returns the number of unique customers who placed orders." Create a minimal table to refute this and write an appropriate query for the goal.

**Exercise 8 — Concurrency bug.** A counter uses a non-atomic read–add–write operation. Give the minimal interleaving (two threads, one increment each) showing the result does not increase by 2.

**Exercise 9 — Assumption scope.** A binary search function expects a **non-decreasingly sorted** list. You pass `[8,1,3]` to the function and get a wrong answer. Has this case refuted the contract? If not, state what kind of counterexample is needed.

### Answers and Hints

**Exercise 1.** Negation is "There exists at least one positive integer `n` such that `n\le n^2`". Choose `n=1`: `1\le1`, so the original statement is false. In fact, `n^2\ge n` for all positive integers.

**Exercise 2.** Choose `n=4`. 4 is divisible by 4, yet not divisible by 8. Antecedent is true, conclusion is false.

**Exercise 3.** Array `[2,1]` has two elements, yet `2` is not the smallest because `1<2`.

**Exercise 4.** Choose `A=\{1\}` and `B=\{1,2\}`. We have `A\subseteq B` yet `A\ne B`.

**Exercise 5.** Amount **6**: greedy `4+1+1` uses 3 coins, whereas `3+3` uses only 2 coins. For positive amounts smaller than 6, the greedy strategy achieves the minimum coin count in this denomination system.

**Exercise 6.** Not equivalent. User U1 completed lesson L1, U2 completed lesson L2, and neither completed the other's lesson. Each user has a completed lesson, yet **there is no single lesson** completed by both.

**Exercise 7.** Two order rows with the same `customer_id=U1` suffice to make `COUNT(*)=2` while there is 1 customer. If `customer_id` is non-`NULL`, `COUNT(DISTINCT customer_id)` can count distinct customers.

**Exercise 8.** Both A and B read initial value 0; A writes 1 and then B writes 1; the final counter is 1 instead of 2. The example applies only when the increment is not executed atomically or without proper synchronization.

**Exercise 9.** Not yet. `[8,1,3]` is unsorted, so it lies **outside the precondition**. One must find a sorted list (possibly empty, with duplicates, or with negative numbers if allowed by the contract) where the function returns an output violating the postcondition.

## 18. Self-Check Questions Before Accepting a Counterexample

1. Have I written the quantified claim and its scope clearly?
2. Did I negate accurately: "for all" into "there exists at least one"?
3. Does the candidate counterexample genuinely belong to the stated domain?
4. For an "if A then B" statement, do I have **A true and B false**?
5. Am I confusing a passing example with a universal proof?
6. Can the input or event sequence be shrunk to reveal the root cause more clearly?
7. Are result-checking criteria strong enough, including data preservation and boundary cases?
8. Does my conclusion refute only the current claim, or am I overgeneralizing wrongly to other statements?
9. If no counterexample is found, did I state the exact scope of the tested domain?

A counterexample is **one valid case that falsifies a universal claim**. Its strength comes from logical structure: only one witness is needed for the negation of "all", whereas proving "all" requires covering the entire domain under the stated assumptions. By writing quantifiers accurately, checking preconditions, targeting boundaries, and shrinking failing cases, we can uncover critical flaws in reasoning, algorithms, and software systems that thousands of passing examples might still miss.
