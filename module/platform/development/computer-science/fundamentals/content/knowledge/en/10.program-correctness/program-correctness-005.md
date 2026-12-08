# Function Contracts and Composing Verified Components

> **Chapter:** Program Correctness  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networks, databases, and practical problems.

Suppose team A writes a **number-array sorting** function, and team B writes a **binary search** function. Both teams test and prove their respective functions correct under certain assumptions. When combined, is the system guaranteed to be right? **Not necessarily.** If team A returns a descending array while team B requires an ascending array, each function can still obey its own contract while their composition fails.

To design reliable systems, we must state clearly what each component **requires before running**, **guarantees upon completion**, **what state it may modify**, and **how it handles errors**. These conditions form a **function contract**. **Compositional verification** relies on a core principle: the guarantees of the preceding component must suffice to meet the requirements of the following component.

After this lesson, you can:

1. Write function contracts using **preconditions, postconditions, invariants, and frame conditions**.
2. Explain Hoare notation \(\{P\}\ C\ \{Q\}\) and distinguish **partial correctness** from **total correctness**.
3. Check the composition rule for two functions: **the postcondition of the first implies the precondition of the second**.
4. Build a complete modular example: **sort a copy → find insertion position → check element presence**.
5. Identify broken contracts caused by empty data, data types, aliasing, side effects, or environmental failures.
6. Distinguish **verification evidence** from **testing**, runtime checks, and trust in external libraries.
7. Apply contract thinking to APIs, operating systems, concurrent programs, networks, and databases.

## 1. Program Correctness Starts with a Clear Specification

Is a function named `search` returning `2` right? To know, we must answer:

- Must the input array be sorted?
- Are positions 0-indexed or 1-indexed?
- If multiple equal elements exist, must it return the first position or any position?
- If not found, must it return `None`, `-1`, or the insertion position?
- Is the function allowed to modify the input array?

Without this information, “correct” is merely a feeling based on examples, not a verifiable or provable claim.

A **specification** describes desired behavior. A **contract** defines the respective responsibilities of **caller** and **callee**:

| Perspective | Responsibility | Example |
|---|---|---|
| **Caller** | Call only when the function's precondition is satisfied | Pass a non-decreasingly sorted array to binary search |
| **Callee** | When precondition holds, fulfill commitments per postcondition | Return the first index satisfying `a[i] >= target` |
| **Both sides** | Agree on data types, error rules, and side effects | 0-based indexing, do not mutate array, define not-found return value |

A good contract can be expressed in prose, tables, type checks, mathematical formulas, or a specification language. Not every contract must be written using formal proof tools.

### 1.1. Minimal Example: Division Function

Suppose `divide(a, b)` operates on finite real numbers, \(b\ne0\), and returns \(a/b\). We can write:

- **Precondition \(P\):** `a`, `b` belong to the allowed finite real domain; \(b\ne0\).
- **Postcondition \(Q\):** the result equals quotient \(a/b\) under the chosen arithmetic model.
- **Frame/effect condition:** does not modify caller data and writes no external state.

If using floating-point numbers, “result equals \(a/b\)” must be interpreted under the **rounding rules of the numeric type and division**, rather than arbitrarily assuming machine outputs equal exact mathematical reals.

When \(b=0\), the precondition is violated. There are two valid designs with **different contracts**:

1. The caller must ensure \(b\ne0\); the function promises no behavior outside the domain.
2. The function checks `b == 0` and raises a specific error or returns a result type representing failure.

**Do not infer** that a function must throw a specific error merely because a precondition is unmet. Error handling must be **specified separately**.

## 2. Four Essential Parts of a Function Contract

### 2.1. Precondition

Precondition \(P\) is a statement that must hold **right before calling the function** to ensure committed behavior applies.

Example:

\[
P(a,t):\quad
a\text{ is a non-decreasingly sorted integer sequence},\
t\text{ is an integer}.
\]

Preconditions can cover **types**, **value domains**, **relations among parameters**, **resource state**, and **access permissions**. An object of type `list[int]` does not guarantee its elements are sorted.

### 2.2. Postcondition

Postcondition \(Q\) describes what the function **commits to upon successful completion**, provided contract assumptions are met.

For a function returning insertion position \(k\):

\[
\begin{aligned}
&0\le k\le |a|,\\
&\forall i<k:\ a_i<t,\\
&\forall i,\ k\le i<|a|:\ a_i\ge t.
\end{aligned}
\]

This specification is stronger than “returns a valid index”: it lets us deduce the **first** position with a value greater than or equal to `t`, or the end of the array if none exists.

### 2.3. Invariant

A **loop invariant** is a property maintained at specific execution checkpoints. An **object invariant** is a property of object state across valid observation boundaries; e.g., `0 <= size <= capacity` for a buffer.

A postcondition can be proven from an invariant combined with a stopping condition. Yet **an invariant is not a copy of the postcondition**: during search, the returned position is not yet known, whereas the candidate interval and properties of excluded regions can already be guaranteed.

### 2.4. Frame Condition and Errors

A contract must also specify what **may** and **may not** change:

- Does the function return a **new** list or sort **in place**?
- Does it write files, send network messages, mutate a database, or update shared variables?
- If a failure occurs mid-way, is caller data intact or partially modified?

In reasoning about program correctness, the **frame condition** states which part of state **is unmodified** or the permitted scope of effects. It is critical when composing two components: the first function's result can be destroyed if the second silently mutates data referenced by both.

| Contract part | Question to answer | Example |
|---|---|---|
| Precondition | When may it be called? | Non-decreasing array, target is integer |
| Postcondition | On success, what is returned? | Right first insertion index |
| Invariant | What must stay true while working? | Excluded regions do not contain target index |
| Frame condition | What is allowed to change? | Does not modify input array |
| Error behavior | What on violation / dependency failure? | Defined error or no guarantee out of domain |

## 3. Hoare Notation and Composition Rules

In Hoare logic, we write:

\[
\boxed{\{P\}\ C\ \{Q\}}
\]

where \(C\) is a program fragment, \(P\) is the precondition, and \(Q\) is the postcondition.

Under **partial correctness** semantics, this statement means: if \(P\) holds before execution, then **if \(C\) terminates normally**, \(Q\) must hold. It does **not** by itself prove \(C\) always halts or never triggers practical runtime faults.

To claim **total correctness**, one must add a termination proof over the precondition domain and clarify abnormal terminations if in scope.

### 3.1. Sequential Composition Rule

If:

\[
\{P\}\ C_1\ \{Q\}
\qquad\text{and}\qquad
\{Q\}\ C_2\ \{R\},
\]

then by the sequential composition rule of Hoare logic:

\[
\boxed{\{P\}\ C_1;C_2\ \{R\}.}
\]

Interpretation: **the first component guarantees Q; Q is precisely what the second component requires; the second component guarantees R**.

In practice, postcondition \(Q_1\) need not match precondition \(P_2\) word-for-word. The required condition is:

\[
\boxed{Q_1\Longrightarrow P_2.}
\]

For example, if `C1` guarantees “the array is sorted non-decreasingly **and** preserves each value's occurrence count”, while `C2` only requires “the array is sorted non-decreasingly”, then `C1`'s guarantee is **stronger** than what `C2` needs. Composition works.

Conversely, if `C1` only guarantees “array contains integers”, while `C2` requires “array contains **sorted** integers”, we lack grounds to compose them.

### 3.2. Consequence Rule

Suppose we already have:

\[
\{P\}\ C\ \{Q\}.
\]

We can use it with a **stronger** precondition \(P'\), when \(P'\Rightarrow P\), and conclude a **weaker** postcondition \(Q'\), when \(Q\Rightarrow Q'\):

\[
\frac{P'\Rightarrow P
\qquad \{P\}\ C\ \{Q\}
\qquad Q\Rightarrow Q'}
{\{P'\}\ C\ \{Q'\}}.
\]

Example: a function valid for **all** integer lists can be called on **non-empty** integer lists, because non-empty lists form a subset of the given domain. If the function guarantees returning the **first index**, a caller may only need the weaker conclusion that the result is **a valid index**.

**One must distinguish the direction of implication:** a caller can impose a stronger input condition, yet cannot skip a requirement the function needs; a caller can rely on less information than the function guarantees, yet cannot infer a stronger commitment.

## 4. Designing a Three-Component Pipeline

We build the functionality:

> Take any integer list and an integer `target`. Create a **non-decreasingly sorted copy** of the list, then find the **first occurrence position of target in the copy**. If target is absent, return position `None`. Do not modify the original list.

Given input:

~~~text
items  = [8, 3, 1, 3]
target = 3
~~~

desired output:

~~~text
sorted_items = [1, 3, 3, 8]
position     = 1
~~~

**Note:** index **1** is the position in the **sorted copy**, not the first position in the original list (the original list has value 3 at indices 1 and 3 — in this example the first position happens to coincide). To avoid ambiguity, we will always return both the sorted copy and the position in that copy.

### 4.1. Contract of Component A: `sort_copy(items)`

**Precondition A:** `items` is a finite list of Python integers of exact type `int`; empty lists, negative numbers, zero, and duplicates are allowed.

**Postcondition A:** returns a new list `ordered` satisfying:

1. `ordered` is sorted **non-decreasingly**.
2. `ordered` is a **permutation** of `items`, i.e., preserves the exact occurrence count of each value.
3. `len(ordered) == len(items)`.

**Frame condition A:** does not modify caller's `items` list.

This component needs no knowledge of `target` and does not decide the search outcome.

### 4.2. Contract of Component B: `lower_bound_sorted(ordered, target)`

**Precondition B:** `ordered` is an integer list sorted non-decreasingly; `target` is an integer.

**Postcondition B:** returns integer `k` such that:

\[
\begin{aligned}
&0\le k\le n,\quad n=|ordered|,\\
&\forall i<k:\ ordered[i]<target,\\
&\forall i,\ k\le i<n:\ ordered[i]\ge target.
\end{aligned}
\]

**Frame condition B:** does not modify list `ordered`.

**Connection relation:** A's guarantee “sorted non-decreasingly” satisfies B's most critical precondition. A's multiset preservation will further be needed to conclude whether the element existed in the **original input**.

### 4.3. Contract of Component C: Determining Whether Found

Given `k` from B and sorted `ordered`:

~~~text
If k < len(ordered) and ordered[k] == target:
    return position k
Else:
    return None
~~~

From postcondition B, if `k<n` then `ordered[k]` is the first element **not smaller than** `target`. If it equals `target`, position k is the **first occurrence**. If it is larger, all elements after k are no smaller than it so none can equal `target`; all elements before k are smaller than `target`. If `k=n`, all elements are smaller than `target`. Thus checking at k suffices to determine **whether target exists** in the copy.

Because A preserves occurrence counts of every value, target being present in the copy is **equivalent** to target being present in the original list.

### 4.4. Contract Composition Diagram

~~~text
Any valid input
  items: list[int], target: int
              |
              v
     A: sort_copy(items)
     Guarantees:
     - ordered is non-decreasing
     - ordered preserves multiset of items
     - items is unmodified
              |
              |  Q_A  =>  P_B
              v
  B: lower_bound_sorted(ordered, target)
     Guarantees:
     - 0 <= k <= n
     - before k: elements < target
     - from k: elements >= target
              |
              |  Q_B  =>  condition to check at k
              v
  C: decide k or None
              |
              v
  (ordered, first position in ordered or None)
~~~

This pipeline illustrates **modular verification**: we do not need to re-analyze every line of sorting inside each line of search; instead, we rely on the proven or trusted contract of component A.

## 5. Python Implementation: Contracts Linked in Code

The Python 3 snippets below illustrate the implementation and expected assertions. They are **study code**, not executed as part of lesson authoring.

### 5.1. Component A: Sorting a Copy via Insertion Sort

~~~python
def sort_copy(items: list[int]) -> list[int]:
    """Return a new non-decreasing list preserving the multiset of items.

    items must be a list and every element must have exact type int.
    TypeError if data is outside the specified domain.
    Does not modify the original list.
    """
    if type(items) is not list:
        raise TypeError("items must be a list")
    if any(type(x) is not int for x in items):
        raise TypeError("all items must be integers")

    ordered = items.copy()
    for i in range(1, len(ordered)):
        key = ordered[i]
        j = i - 1
        while j >= 0 and ordered[j] > key:
            ordered[j + 1] = ordered[j]
            j -= 1
        ordered[j + 1] = key
    return ordered
~~~

This is insertion sort. **Outer invariant** at the start of iteration `i`: slice `ordered[:i]` is sorted and consists of the exact elements originally from prefix `items[:i]` (including counts); the unprocessed suffix has not been reordered by earlier iterations. In each iteration, we temporarily hold `key`, shift larger elements right, and insert `key` into the right position.

Do not demand “the array is always a complete permutation at **every single assignment inside the inner loop**”: while shifting elements, `key` is held in a temporary variable and some value may temporarily appear twice in the array. The permutation invariant should be checked at the **boundary after finishing an insertion pass**, or state must be extended to include variable `key`.

### 5.2. Component B: Finding First Position via Binary Search

~~~python
def lower_bound_sorted(ordered: list[int], target: int) -> int:
    """Precondition: ordered is non-decreasing, holds ints; target is int.

    Returns k such that all i < k: ordered[i] < target,
    and all i >= k in array: ordered[i] >= target.
    Does not mutate ordered. Does not self-check sortedness.
    """
    left = 0
    right = len(ordered)
    while left < right:
        mid = left + (right - left) // 2
        if ordered[mid] < target:
            left = mid + 1
        else:
            right = mid
    return left
~~~

**Invariant** at the loop condition check:

\[
\begin{aligned}
&0\le left\le right\le n,\\
&\forall i<left:\ ordered[i]<target,\\
&\forall i,\ right\le i<n:\ ordered[i]\ge target.
\end{aligned}
\]

If `ordered[mid] < target`, non-decreasing order lets us discard the entire region up to `mid` and set `left=mid+1`. Otherwise, `ordered[mid] >= target` lets us set `right=mid`. In both branches, length `right-left` strictly decreases while the loop runs. Upon halting, `left=right=k`, and the invariant yields postcondition B.

**Design note:** function B deliberately **does not re-verify** whether `ordered` is sorted. With the precondition guaranteed by the caller, binary search needs only \(O(\log(n+1))\) comparisons in the standard model. If B scanned the whole array to check sortedness on every call, cost would become \(O(n)\); that is a different contract/architectural choice.

### 5.3. Composed Component: Returning Copy and Position

~~~python
def find_first_in_sorted_copy(
    items: list[int], target: int
) -> tuple[list[int], int | None]:
    """Return (sorted copy, first position or None).

    Success contract:
    - items is a list of ints; target has exact type int.
    - copy has the same value multiset, sorted non-decreasingly.
    - position (if present) is the first index equal to target in copy.
    - original items is unmodified.
    """
    if type(target) is not int:
        raise TypeError("target must be an integer")

    ordered = sort_copy(items)
    k = lower_bound_sorted(ordered, target)
    if k < len(ordered) and ordered[k] == target:
        return ordered, k
    return ordered, None


original = [8, 3, 1, 3]
assert find_first_in_sorted_copy(original, 3) == ([1, 3, 3, 8], 1)
assert original == [8, 3, 1, 3]
assert find_first_in_sorted_copy(original, 7) == (
    [1, 3, 3, 8], None
)
assert find_first_in_sorted_copy([], 3) == ([], None)
~~~

In Python, `bool` is a subclass of `int`. This lesson chooses a **strict** contract: `type(x) is int`, rejecting `True` or `False` as integer data. Specifying this rule explicitly prevents mismatches between components on value domains.

### 5.4. Proving the Composed Function at Contract Level

Assuming input `items` is an integer list and `target` is an integer:

1. By contract A, `ordered` is non-decreasing and preserves the multiset of `items`.
2. Hence B's precondition is satisfied: `ordered` is non-decreasing and `target` has the right type.
3. By contract B, `k` lies in `[0,n]`, all elements before k are smaller than target, and all elements from k onward are greater than or equal to target.
4. If `k<n` and `ordered[k]==target`, `k` is the first index with value target in `ordered`.
5. Otherwise, no element equal to target exists in `ordered`; returning `None` is right.
6. A does not modify `items`, B only reads `ordered`, C only reads `ordered`, so the original list remains untouched.

Conclusion: **the composed function satisfies its stated contract** provided commitments A/B hold in the execution environment and no data mutation violates assumptions.

This argument **does not automatically prove** that every line of library code is bug-free, that hardware cannot fail, or that the program is not modified after verification. It pinpoints exactly **which assumptions must be trusted** to lift local evidence into evidence for overall functionality.

### 5.5. Cost of Composition

Let N be list length, with integer comparisons and assignments taking constant cost:

- `sort_copy` uses insertion sort: worst-case \(O(N^2)\) time, \(O(N)\) memory for the copy.
- `lower_bound_sorted` uses \(O(\log(N+1))\) checks and \(O(1)\) auxiliary memory.
- The composed function takes \(O(N^2+\log(N+1))=O(N^2)\) time and \(O(N)\) auxiliary memory.

Under the same contract A, if we swap in a sorting algorithm guaranteeing \(O(N\log N)\) in an appropriate comparison model, we improve overall pipeline complexity **without changing B's contract**. That is the value of modular design: replacing components by **contracts and resource requirements** rather than depending on internal details.

## 6. When Two Components Are Right Individually Yet Fail When Composed

### 6.1. Guarantee Weaker Than Required Condition

Suppose component A only returns a sequence **that has been traversed**, without promising order. Component B is binary search and requires a **non-decreasing** sequence.

~~~text
Q_A: sequence is list[int]
P_B: sequence is list[int] and non-decreasing

Q_A does not imply P_B
=> Insufficient basis for composition
~~~

A counterexample is `[9, 1, 7]`. Data type guarantee holds, yet binary search can discard the region containing the answer.

**Fix:** add a contract-compliant sorting step, switch B to an algorithm not needing sorted data, or strengthen A's specification if A actually sorts.

### 6.2. Empty Output Accepted by A Yet Invalid for B

Suppose A filters positive numbers:

~~~python
def only_positive(values):
    return [x for x in values if x > 0]
~~~

Function A can return `[]`. Component B computes an average and **requires a non-empty list**. Even though A obeys “filter positive numbers” and B obeys “compute mean of non-empty list”, the pair A→B is **unsafe** on input `[-2,0]`.

Fix at the junction:

~~~python
filtered = only_positive(values)
if not filtered:
    result = None  # Under new contract: no mean exists.
else:
    result = sum(filtered) / len(filtered)
~~~

The composed function's contract must define the meaning of `None` or alternative handling when data is empty. This is **adding conditions and handling branches**, not merely a trick to avoid division-by-zero errors.

### 6.3. Data Changes During Composition

A returns a sorted list, yet another thread modifies the list's contents before or while B searches. B is no longer guaranteed to see a non-decreasing array **throughout its entire run**.

In this case, `Q_A\Rightarrow P_B` at a **single instant** is insufficient. Contracts are needed for:

- Ownership or modification rights over data.
- Snapshots or locks protecting the data region.
- Lifetime over which preconditions remain valid.
- How concurrent operations are observed.

**Sequential reasoning does not automatically imply safety under all interleavings** of a multithreaded program.

## 7. Contracts, Side Effects, and Shared References

A function can modify **values beyond its return value**. Ignoring side effects can break module composition even when every individual call returns the right number.

### 7.1. Distinguishing Returning a Copy from Mutating In Place

~~~python
def sorted_copy(values):
    return sorted(values)  # Returns new list.


def sort_in_place(values):
    values.sort()           # Mutates passed-in list.
    return None
~~~

Both functions can produce a sorted list, yet their **frame conditions differ**. A caller expecting original data to stay unchanged will have its contract broken if `sorted_copy` is replaced by `sort_in_place` without adjusting usage.

### 7.2. Aliasing: Two Names Pointing to One Object

~~~python
first = [3, 1, 2]
second = first
second.sort()

assert first == [1, 2, 3]
~~~

`first` and `second` are two references to the **same list object**. Mutating through `second` alters data observed through `first`.

To compose components rightly, one must know which data **is owned by whom**, which function has mutation rights, and whether **shared references** can exist.

For nested structures, a shallow copy (`copy()`) creates a new outer list yet **inner elements may still be shared objects**. One must not conclude “copied means completely unshared state” if elements are mutable lists or objects.

### 7.3. Contracts for State Updates

Suppose `withdraw(account, amount)` reduces a balance. Preconditions might be positive amount and sufficient balance; postcondition on success:

\[
balance_{\text{after}}
=balance_{\text{before}}-amount.
\]

A frame condition might require: **do not modify other accounts**. Under concurrent withdrawals, balance checking and updating must be properly guaranteed by synchronization or transaction mechanisms; otherwise, two individual withdrawals can both pass the check while total withdrawn exceeds balance.

A contract for **shared state** must describe more than a mathematical function \(y=f(x)\).

## 8. Modular Composition via “Assume and Guarantee”

A practical mindset is **assume–guarantee reasoning**:

- Component A **assumes** \(P_A\), **guarantees** \(Q_A\).
- Component B **assumes** \(P_B\), **guarantees** \(Q_B\).
- To compose A→B, we must prove \(Q_A\Rightarrow P_B\), while ensuring conditions on state, effects, timing, and errors are not violated.

| Aspect | A guarantees | B requires | Composable? |
|---|---|---|---|
| Data type | `list[int]` | `list[int]` | Yes for type |
| Order | Non-decreasing | Non-decreasing | Yes for order |
| Duplicates | Preserves occurrence counts | Allows duplicates | Yes |
| Empty data | May be empty | Accepts empty | Yes |
| Data mutation | Does not mutate original | Data stable during call | Yes in sequential model |
| Error outcomes | A can raise `TypeError` | B does not handle A's errors | Must be specified in composed function |

**The same word “correct” must be tied to scope:** a proof for A does not implicitly confirm B handles every value A can return. The junction between contracts is a **separate verification obligation**.

### 8.1. From Two Elements to an Entire Pipeline

For \(C_1,C_2,\ldots,C_m\), the general principle is:

\[
Q_1\Rightarrow P_2,\quad
Q_2\Rightarrow P_3,\quad\dots,\quad
Q_{m-1}\Rightarrow P_m.
\]

In addition, initial system conditions must imply \(P_1\), and the final postcondition must suffice for external requirements.

Pairwise checking is **useful yet insufficient if effects impact another step's assumptions**. For instance, step three mutates data that step four assumed unchanged; or a global variable updates between step two and step three.

### 8.2. Outputs Can Carry Proof or Type Constraints

In some strong type systems, information can be encoded as:

~~~text
UnsortedArray
     │ sort
     ▼
SortedArray  ← constructed only by function guaranteeing sortedness
     │ lower_bound
     ▼
InsertionIndex
~~~

This is a conceptual diagram, not syntax of a specific language. A `SortedArray` type can make passing an unsorted array into search harder to do by mistake, yet **types are trustworthy only when creation and mutation rules protect the sortedness invariant**.

An object carrying a “verified label” while still allowing arbitrary order mutations will not automatically stay safe.

## 9. Replacing Components: What Is Allowed to Change?

Suppose an old library and a new library expose the same interface. To swap without breaking programs relying on the old library, the rule is:

- The replacement **must not require a stronger precondition** that old callers did not guarantee.
- The replacement **must not provide a weaker postcondition** than what old callers rely on.
- Important contract guarantees regarding side effects, errors, and resources must remain compatible.

If the old contract permitted **empty lists** and the new version requires **non-empty**, it has **strengthened input demands** and can break previously valid callers.

If the old contract guaranteed finding the **first position** of an element and the new version returns only **any position**, it **weakens results** callers may depend on.

Conversely, a new function accepting **more inputs** and returning results **satisfying at least all old commitments** is generally behaviorally compatible.

### 9.1. Expressed in Logic

Given old contract \((P_{\text{old}},Q_{\text{old}})\) and new contract \((P_{\text{new}},Q_{\text{new}})\), a criterion to check for old calls is:

\[
P_{\text{old}}\Rightarrow P_{\text{new}}
\]

and on calls within the old domain, new results must satisfy:

\[
Q_{\text{new}}\Rightarrow Q_{\text{old}}.
\]

This is the spirit of **behavioral subtyping / contract refinement**. For real systems, one must also inspect exceptions, order of side effects, atomicity, timeouts, and non-functional commitments.

**Specifically:** replacing a function with a version that “validates inputs more strictly” is not always a compatible upgrade. If the old version was valid on that input, rejecting it in the new version changes the contract.

## 10. Error Handling Is Also Part of a Contract

Functional contracts often describe what happens **upon success**. Yet real programs can encounter:

- Wrong types, out-of-range values, missing required fields.
- Out of memory, file read errors, network errors, DB errors.
- Timeouts when remote dependencies run slowly.
- Concurrently modified data or expired sessions.

One must define **error classifications** and **which parts of state remain guaranteed**.

### 10.1. “Rejecting Bad Input” Differs from “Committing on Good Input”

In the Section 5 example, `sort_copy` checks types and raises `TypeError` if wrong. `lower_bound_sorted` instead requires the caller to guarantee sortedness and **does not check** sortedness itself.

This is not contradictory: the two functions have **different contract decisions**.

When writing public APIs, specify for each scenario:

| Scenario | A contract design choice |
|---|---|
| Valid data | Return right result and ensure published side effects |
| Wrong type | Raise `TypeError` or return structured error code |
| Out-of-domain value | Raise `ValueError` or return error code |
| Not found | Return `None`, `-1`, empty list, or optional result type |
| Unavailable dependency | Return retryable error or transition to failed state |

“Not found” can be a **normal outcome**, not an exception. Making this distinction is part of the specification, not left to the algorithm to decide on its own.

### 10.2. Contracts on Atomicity Upon Failure

Suppose `transfer(A,B,x)` executes:

~~~text
1. Deduct x from A
2. Add x to B
~~~

If the program fails between the two steps, total balance temporarily changes. A transaction-level contract may require **either both steps commit, or neither step takes permanent effect**. This is an **atomicity** requirement.

Rightness of the two individual addition/subtraction operations **does not guarantee** atomicity. To compose them into a transaction with desired correctness, one must use transaction management, isolation, and recovery mechanisms suited to the DBMS and environment.

## 11. Verification and Testing Complement Rather Than Replace Each Other

**Verification** is the process of establishing or providing evidence that a program/component meets its specification. Evidence can be a formal proof in a clear model, static analysis with defined guarantees, or a combination of techniques. **Testing** runs the program on specific inputs and compares observed outputs against expectations.

| Method | What evidence does it give? | Limitations |
|---|---|---|
| **Mathematical proof** | General claim under model assumptions | May miss discrepancies between model and implementation |
| **Static analysis** | Detects/proves certain properties without running all inputs | Depends on tool capabilities and limits |
| **Unit testing** | Component runs rightly on tested cases | Does not cover all inputs |
| **Integration testing** | Interface contracts work on tested combinations | Hard to cover all states and environments |
| **Property-based testing** | Many auto-generated inputs satisfy expected relations | Results still depend on generator, oracle, and case count |
| **Production monitoring** | Observes real behavior and detects violations at runtime | Not proof that every case is safe |

A library labeled “verified” must state **which properties were verified**, under **what model**, on **which version**, and under **which environmental assumptions**. No single abstract certification guarantees all properties of all systems.

### 11.1. Unit and Integration Tests for the Composed Example

~~~python
import unittest


class TestComposedSearch(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(find_first_in_sorted_copy([], 5), ([], None))

    def test_duplicates(self):
        original = [8, 3, 1, 3]
        result = find_first_in_sorted_copy(original, 3)
        self.assertEqual(result, ([1, 3, 3, 8], 1))
        self.assertEqual(original, [8, 3, 1, 3])

    def test_not_found(self):
        self.assertEqual(
            find_first_in_sorted_copy([5, 1, 9], 4),
            ([1, 5, 9], None),
        )

    def test_boundaries(self):
        self.assertEqual(find_first_in_sorted_copy([1], 1), ([1], 0))
        self.assertEqual(find_first_in_sorted_copy([1], 2), ([1], None))

    def test_reject_invalid_types(self):
        with self.assertRaises(TypeError):
            find_first_in_sorted_copy([1, True], 1)
        with self.assertRaises(TypeError):
            find_first_in_sorted_copy([1, 2], "1")


if __name__ == "__main__":
    unittest.main()
~~~

The commands above are **illustrative code runnable together with the three functions in Section 5**, not a report of a passing run. An integration test suite must check return values, **non-mutation of input**, empty cases, duplicates, and data types.

### 11.2. Checking General Properties

For valid inputs, one can check the following **properties**:

1. `ordered` is sorted non-decreasingly.
2. `ordered` and `items` have the exact same occurrence counts for each number.
3. Original `items` is unchanged after calling the function.
4. If `pos` is an index, `ordered[pos] == target` and all indices smaller than `pos` contain values smaller than `target`.
5. If `pos is None`, no element of `ordered` equals `target`.

A property-based testing framework can generate many lists and targets to check. However, **testing many inputs does not replace general proof**; it may also miss ultra-rare bugs or environment-state-dependent bugs.

### 11.3. Runtime Contracts and `assert`

In Python, `assert` is useful during development to catch broken invariants in test conditions. Yet Python can **ignore `assert` when run with optimization flag** `-O`. Therefore:

- Do not use `assert` as the sole mechanism to validate untrusted inputs at API boundaries.
- Do not confuse “having an `assert` statement” with “property is proven”.
- Consider checking cost: an invariant scanning the entire array every iteration can raise complexity in debug builds.

**Design by contract** is an approach to designing clear responsibilities; **runtime contract checking** is merely one method for detecting contract violations at runtime.

## 12. System-Level Contracts: Timing, State, and Reliability

A function right in return value can still fail system requirements if it returns results too late, duplicates effects, or loses data.

### 12.1. Network API Example

Suppose `create_order(request)` is called from a mobile app. An API-level contract may specify:

- Request is valid in data and authentication.
- On success, creates **one order** and returns the order ID.
- With the same valid idempotency key, a retried request **does not create a second order**.
- If the connection drops after the server has committed, the caller needs a way to query status or retry safely.

The order-total calculation algorithm may have been verified right, yet the system still violates the contract “one request creates only one order” without duplicate-submission handling. **System-wide contracts** cannot be deduced merely by adding arithmetic properties of individual functions.

### 12.2. Time-Dependent Preconditions

A record-reading function might require “transaction is open” or “token has not expired”. These conditions can change **between check time and use time**, creating a *time-of-check to time-of-use* (TOCTOU) issue.

Example:

~~~text
Check user still has access permission
             │
       permission revoked
             │
Access resource based on stale check result
~~~

To uphold security contracts, appropriate checks at time of use, atomic operations, or sessions/snapshots with defined permission semantics are needed. A proof valid in an **immutable data** model does not guarantee correctness in an environment where conditions change.

### 12.3. Object and Transaction Invariants

An `Inventory` object may commit to:

\[
0\le reserved\le available+reserved.
\]

Yet the formula above is not enough to express all warehouse rules. We often need invariants such as **non-negative physical inventory**, **reserved quantity not exceeding total allocatable stock**, and **each order reserves stock only once**. Variables and equations must reflect the business model accurately.

More importantly, invariants must be protected at **observable boundaries** (e.g., after commit), and concurrent operations must not both pass checks based on stale state.

### 12.4. Resource Conditions Can Also Be Contracts

A service may need to meet a response time below a threshold under a specific load profile. This is a **non-functional contract**: inputs include data size, machine configuration, concurrent request count, and network conditions.

Proving an algorithm uses \(O(n\log n)\) operations does not guarantee it meets **100 ms** on every device. Providing latency commitments requires resource models, operational limits, and appropriate benchmarking.

## 13. Reviewing Junctions: Responsibility Table Before Integration

When composing two functions or two services, draft a short table:

| Question | What to confirm |
|---|---|
| **Types and domains** | Is A's output the right type/domain accepted by B? |
| **Data relations** | Does A guarantee ordering, uniqueness, or formatting required by B? |
| **Empty and not-found** | Does B handle `[]`, `None`, and error codes per contract? |
| **Effects** | Could B mutate A's data or state used by another component? |
| **Errors** | If A fails, does the flow stop properly and keep state consistent? |
| **Timing** | Do checked conditions still hold when B uses the data? |
| **Resources** | Does the composition meet time/memory/I/O limits? |
| **Evidence** | Are A and B's commitments based on proofs, tests, or library assumptions? |

### 13.1. Function Contract Document Template

~~~text
Function name:
Purpose:

Inputs:
  - Parameters, types, units
  - Valid domain and inter-parameter relations

Preconditions:
  - Properties the caller must guarantee

Postconditions on success:
  - Returned value or state
  - Relations that must hold

Effects / frame condition:
  - Which data may be modified
  - Which data must remain unchanged

Error behavior:
  - Error types, codes, or result type
  - State commitments upon failure

Operational limits:
  - Time, memory, or resources when required

Evidence:
  - Invariants, proofs, test suites
  - Version and unverified assumptions
~~~

Not every small function needs such a long document, yet when a component is **widely reused** or sits at a **system boundary**, a short yet precise contract can prevent many integration bugs.

## 14. Common Misconceptions About Contracts and Modular Verification

| Misconception | Why wrong | Right way to think |
|---|---|---|
| “Two functions right separately always compose rightly.” | Previous function's postcondition may not satisfy next function's precondition | Check \(Q_A\Rightarrow P_B\) |
| “Type `list[int]` guarantees sortedness.” | Element type carries no ordering relation | Need extra constraint or invariant-enforcing type |
| “Contracts are only parameter types.” | Also domains, relations, outputs, effects, and errors | Write pre/postconditions and frame conditions |
| “Callers need not care about preconditions.” | Function guarantees may apply only on valid domain | Clarify who validates data |
| “`assert` in code is a proof.” | It only checks executed cases and can be disabled | Distinguish runtime checks from general reasoning |
| “Copying a list eliminates aliasing.” | Nested elements can still be shared | Consider shallow/deep copy and ownership |
| “Mathematically verified means no tests needed.” | Implementation, inputs, and environment can differ from model | Combine proofs, tests, and real measurements |
| “Returning `None` means an error.” | May be a valid “not found” outcome | State all outcome branches in specification |
| “A new function accepting fewer inputs can replace the old one.” | Old callers may pass inputs previously valid | Do not strengthen preconditions when substituting |
| “Success contract covers network errors too.” | Right logic does not guarantee infrastructure availability | Design error behavior and recovery separately |

## 15. Practice Exercises

**Exercise 1 — Writing a contract.** Function `sqrt_nonnegative(x)` returns the non-negative square root of x. Identify the precondition, postcondition, and behavior when x is negative that need clarification.

**Exercise 2 — Composable or not?** A returns an arbitrary integer list; B runs rightly only when the list is sorted non-decreasingly. Can the two functions be composed directly while guaranteeing rightness for all inputs? Give a fix.

**Exercise 3 — Strong/weak conditions.** Function A guarantees the result is a **positive** integer; B only requires a **non-negative** integer. Does A's postcondition suffice for B's precondition? What if the two conditions are reversed?

**Exercise 4 — Search result.** Given `items=[4,2,4,1]`, `target=4`, what must `find_first_in_sorted_copy` return? To which sequence does this position belong?

**Exercise 5 — Duplicate elements.** Why is guaranteeing only “the sequence is sorted” insufficient if the composed function's contract requires concluding whether target exists in the original list? What additional guarantee is needed?

**Exercise 6 — Empty list.** Function A filters positive numbers from `[-3,0]`; B computes the mean and requires a non-empty list. State the missing junction condition; propose a contract for the composed function handling this case.

**Exercise 7 — Aliasing.** Why can `second=first; second.sort()` cause the caller to observe `first` mutated? What frame condition is needed if the requirement is not modifying input?

**Exercise 8 — Counterexample when swapping libraries.** The old version of a search function allowed empty lists; the new version raises an error on empty lists. Is this a fully compatible replacement?

**Exercise 9 — Hoare and termination.** From \(\{P\}\ C\ \{Q\}\) under partial correctness, can we conclude C definitely halts? What additional evidence is needed?

**Exercise 10 — Contract testing.** Design at least five cases for `find_first_in_sorted_copy` covering empty, duplicates, not found, already sorted data, and wrong types.

**Exercise 11 — API and duplicate submissions.** An order-creation API calculates total amount rightly yet can create two orders when a client retries after a timeout. What is missing from the system-wide contract?

**Exercise 12 — Proving three-component composition.** Given A guarantees `ordered` is a sorted permutation of `items`, B returns lower bound `k`, and C returns `k` when `ordered[k]==target` or `None` otherwise. Summarize why A→B→C returns the first index in the copy and rightly decides presence/absence in the original input.

**Exercise 13 — State preservation.** A money transfer deducts from the sender's balance yet loses connection before crediting the receiver. Why are two right arithmetic operations insufficient to guarantee a right transaction?

**Exercise 14 — Resources and contracts.** An algorithm is right on all valid inputs yet takes 30 seconds on one input while the API's SLA requires responding within 2 seconds under published load conditions. What else must you evaluate?

### Answer Hints

1. Precondition: \(x\ge0\) and within allowed numeric domain. Postcondition: result \(y\ge0\), \(y^2=x\) in real arithmetic; machine floating-point implementations need error/rounding rules. For negative x, clearly specify **rejection**, complex numbers, or other handling.
2. **Not yet.** B needs “sorted” while A does not guarantee it. Fix with a sorting step, replace B with linear search, or change A's contract if it actually returns an ordered sequence.
3. **Yes:** positive numbers are always non-negative. If A only guarantees non-negative yet B requires positive, value **0** is a counterexample.
4. Sorted copy is **[1,2,4,4]**, first position of 4 is **2**, so result is `([1,2,4,4],2)`. Index 2 belongs to the **copy**, not the original list.
5. Mere sorting could change/drop elements unless data preservation is guaranteed. Need commitment to **preserve element multiset**, or an equivalent commitment on each value's existence.
6. A can return **[]**, while B requires a non-empty list, so \(Q_A\not\Rightarrow P_B\). The composed function can return `None` when the filtered list is empty; otherwise compute the mean per defined contract.
7. `second` and `first` reference the same object. `sort()` mutates that exact object. Must guarantee **no input mutation**, e.g., returning a new copy.
8. **No**, because the new version **strengthened the precondition**; a valid call under the old contract can now be rejected.
9. **No**. A partial-correctness Hoare triple only speaks about results **if the program terminates normally**. Additional **termination** reasoning is needed, such as a non-negative integer quantity strictly decreasing across loops.
10. Examples: `([],3)`, `([3,1,3],3)`, `([5,1],4)`, `([1,2,3],1)`, `([1,2], "2")`; verify values, indices, `None`, error types, and preservation of the input list.
11. Missing **idempotency** policy and mechanism, transaction control, status querying, and timeout/retry handling to prevent duplicate effects on repeated requests.
12. A makes B valid because the sequence is non-decreasing; B ensures elements before k are smaller than target and elements from k onward are not smaller; checking `ordered[k]` rightly decides whether an element equals target, with k being the first occurrence if present. A's multiset preservation connects that conclusion to the **original input**.
13. The total-balance invariant can be broken at observation boundaries. Proper **atomicity, isolation, and recovery/rollback** are needed so both operations take effect together or neither does per contract.
14. Must inspect **non-functional contracts** and measurement conditions: algorithmic complexity, hardware, data size, I/O, concurrent load, timeouts, and architectural optimizations; right output alone does not guarantee meeting latency bounds.

## 16. Checklist Before Concluding a System Composed from Right Functions Is Right

- [ ] I have explicitly stated **types, domains, preconditions, and postconditions** of each component.
- [ ] I understand key **invariants** and termination assumptions inside each function.
- [ ] I checked \(Q_A\Rightarrow P_B\) at every junction.
- [ ] I distinguished **return values** from **state-mutation effects**.
- [ ] I checked **empty**, wrong-type, not-found, and impossible-state cases.
- [ ] I know which function **validates data** and which **trusts the caller to satisfy preconditions**.
- [ ] I defined behavior upon **mid-execution failure**, especially for transactions and I/O.
- [ ] I examined **aliasing, shared data, check-time vs use-time, and concurrent operations**.
- [ ] I do not claim “verified” without stating **scope, model, and assumptions** of the evidence.
- [ ] I use unit, integration, and property-based tests to **complement**, not replace, proofs.
- [ ] When replacing a component, I ensure old callers do not lose commitments they rely on.
- [ ] I accounted for **end-to-end** cost, not only single-function complexity.

**Core takeaway:** function contracts turn “this function is right” into a **conditional and verifiable** commitment. Composing reliable components requires proving **guarantees of the previous step meet requirements of the next**, while preserving constraints on effects, state, errors, and environment. That is the foundation of modular verification thinking: moving from correctness of small algorithms to reliability of structured programs, network services, and real data-processing systems.
