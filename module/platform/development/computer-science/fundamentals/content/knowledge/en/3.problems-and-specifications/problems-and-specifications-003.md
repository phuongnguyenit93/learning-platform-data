# Preconditions, Postconditions, and Solution Contracts

An algorithm can run without errors, return a plausible-looking value, and still solve the **wrong problem**. For instance, a search function returns "not found" when the element is actually in the list; the cause does not always lie in a buggy line of code, but may lie in the function author **implicitly assuming the list was sorted**, while the caller did not know about that assumption.

To communicate clearly between the problem poser, designer, and implementer, we need a **specification**: a verifiable description of what must be true before executing the solution, what is guaranteed afterward, and which cases fall outside the committed scope. In computer science, this way of expressing things typically uses **preconditions**, **postconditions**, **invariants**, and **contracts**.

This lesson belongs to the *Problems and Specifications* chapter, while connecting computational thinking with logic, algorithms, data structures, complexity, and how programs interact with databases, operating systems, and networks. The goal is not merely to write solutions that work for a few examples, but to **state what "correct" means before writing code**.

## 1. From Vague Requirements to Testable Specifications

Consider the requirement: "Write a function to find the position of a number in a list."

That requirement leaves unspecified:

- Is the list sorted beforehand?
- May the input list be modified?
- If the number appears multiple times, return any position or the first position?
- What should be returned if not found?
- Does indexing start at 0 or 1?
- Does the function need to be efficient for very long lists?

Two programs returning different positions of the same duplicate element may both be correct if the specification only asks for **a valid position**. Conversely, if the specification asks for the **first position**, only one of them can be correct. Thus, you cannot evaluate a program's output without knowing the **contract it must fulfill**.

A minimal specification should clarify four components:

| Component | Question to answer | Search example |
| --- | --- | --- |
| **Input and validity domain** | What does the solution accept? Which values or states are allowed? | A list of integers sorted non-strictly ascending and a target integer. |
| **Precondition** | What must be true before starting? | Elements in the list are in non-decreasing order. |
| **Postcondition** | If completed per contract, what must the output and state be? | Returns a valid index matching the target, or a not-found indicator when absent. |
| **Additional commitments** | Are there requirements on data mutation, errors, performance, or resources? | Do not modify the list; logarithmic search time under appropriate assumptions. |

From here we can distinguish **specification** from **implementation**. "Use a `while` loop, two variables `left`, `right`, and halve the search range" describes *how to do it*. "If the list is ordered, the result is a valid index or an absence indicator" describes *the outcome to achieve*. Multiple algorithms can satisfy the same specification.

## 2. Preconditions: What May the Solution Assume?

A **precondition** is a proposition about the inputs or system state that must be true **before** the solution starts in order for the contractual guarantees to apply.

For example, for integer division `divide(a, b)`, a natural precondition is `b != 0`. For binary search, the key precondition is that the list is sorted according to the same ordering relation the algorithm uses for comparisons.

A precondition need not refer to only a single parameter; it can describe **relationships among multiple values** or the state of the whole system.

| Problem | Example precondition | Why needed? |
| --- | --- | --- |
| Division `a / b` | `b ≠ 0` | Division by 0 is undefined in ordinary arithmetic. |
| Access `a[i]` | `0 ≤ i < len(a)` | Index must lie within array bounds. |
| Binary search | `a[0] ≤ a[1] ≤ ... ≤ a[n-1]` | Halving the search interval relies on ordering. |
| Withdraw from balance | `amount > 0` and `balance ≥ amount` | Ensures a successful transaction does not create a negative balance under the chosen rules. |
| Traverse a graph | Starting vertex ID exists | Ensures starting traversal is meaningful. |

A **weaker precondition** accepts more input states. For instance, requiring a "non-empty list" is stronger than requiring "any list" because it excludes the empty case. When building a shared library, avoid imposing conditions **stricter than what the algorithm truly needs**, as doing so makes the function harder to reuse.

Do not confuse a precondition with **wishful thinking**. Writing "users always send valid data" does not automatically make data valid. If values arrive from a form, file, or network, the system needs a place to perform checks, conversions, or error handling. A contract is trustworthy only when it is clear **who is responsible for upholding the precondition**.

## 3. Postconditions: What Must the Solution Guarantee?

A **postcondition** is a proposition that must be true after the solution completes successfully under the stated conditions. It can describe:

1. **Return value:** which set the result belongs to and what relationship it satisfies with the input.
2. **Post-execution state:** which data changed and which data stayed unchanged.
3. **Conservation properties:** for example, the sum of balances across two accounts does not change after a successful internal transfer.
4. **Different outcome cases:** success, not found, invalid data, or business-rule failure.

For example, for a pure function computing squares `square(x)`, we can require:

```text
Pre:   x is an integer in a domain safely supported by the data type and multiplication
Post:  result = x * x
Frame: x is unchanged
```

To write postconditions for operations that mutate data, it is often necessary to distinguish **before-state** from **after-state**. One can write `balance_before` and `balance_after`, or `B` and `B'`.

For example, withdrawing amount `m` from balance `B` when funds are sufficient:

\[
P:\quad m>0 \land B\ge m
\]

\[
Q:\quad B'=B-m \land B'\ge 0.
\]

The clause `B' ≥ 0` follows from the precondition and update formula, but stating it explicitly helps readers recognize the **business invariant** that must be preserved. If the operation also updates history, the postcondition must also state the added record or observable effect.

### What Must **Not** Change Is Also Part of the Contract

Suppose `updateProfile(userId, displayName)` is only allowed to change the display name. Even if it returns "Success", an implementation that accidentally deletes the avatar is still wrong. A clause like "other profile fields remain unchanged" is called a **frame condition**.

A postcondition stating only "updated name" is often insufficient to prohibit other side effects. In systems with databases, files, caches, or network communication, define the **scope of state** promised to be preserved.

## 4. Solution Contracts and Hoare Triples

In program logic, a classic notation is the **Hoare triple**:

\[
\{P\}\;C\;\{Q\}
\]

Where:

- `P` is the precondition, a proposition about the state before running.
- `C` is a statement, program segment, or algorithm.
- `Q` is the postcondition, a proposition about the state after running.

Basic interpretation: **If `P` holds at the start, and `C` terminates normally, then `Q` must hold after termination.**

Example:

\[
\{x\ge0\}\quad y:=x+1\quad\{y>0\}
\]

If `x` is non-negative, assigning `y = x + 1` makes `y` positive in the mathematical integer model. When implementing with bounded integer types, **overflow** must also be accounted for; this is an example where the precondition must be adjusted to match the execution model.

### Partial and Total Correctness

Two important concepts:

- **Partial correctness:** if the program terminates, the postcondition holds. It does not claim the program is guaranteed to terminate.
- **Total correctness:** for inputs satisfying the precondition, the program **terminates** and the postcondition holds.

An infinite loop may never produce a wrong output, yet it never finishes solving the problem either. For algorithms expected to always answer, reason about both **correctness** and **termination**.

Note: a simple Hoare triple expresses normal termination behavior; if the problem has exceptions, I/O errors, network failures, or operation cancellations, the contract must be extended to specify those outcomes. Real-world system contracts usually involve more branches than a single `Q` proposition.

### A Logical Pitfall: Preconditions Must Not Become an "Escape Hatch"

If a precondition is **unsatisfiable**, such as `x > 10 ∧ x < 0`, then the statement "for all inputs satisfying `P`, the solution is correct" is **vacuously true**: there are no inputs to test. This kind of specification does not solve a real need.

Similarly, a postcondition "the result is some value" can be too weak to catch wrong solutions. A good contract needs a **meaningful input domain** and a **postcondition strong enough to distinguish right results from wrong ones**.

## 5. Complete Example: Binary Search

Binary search is a classic example illustrating the tight link among specification, algorithm, loop invariant, and complexity.

### 5.1. Stating the Contract

The function `binary_search(a, target)` takes an integer sequence `a` and an integer `target`, returning an index where `target` appears or `-1`.

**Precondition:**

\[
\forall i\in\{0,\ldots,n-2\}:\ a[i]\le a[i+1],
\]

with `n = len(a)`. That is, `a` is sorted in **non-decreasing** order. Empty lists and duplicate elements are **permitted**.

**Postcondition:**

\[
\begin{aligned}
&result=-1 \implies \forall i\in[0,n):a[i]\ne target,\\
&result\ne-1 \implies 0\le result<n\land a[result]=target.
\end{aligned}
\]

**Frame condition:** list `a` is not modified. **Duplicate rule:** return **a** valid position, not necessarily the first position.

This contract is sufficient to check various implementations. If the product requirement changes to "find the **first** occurrence", the postcondition must add `∀i < result: a[i] ≠ target` for the found case, and the algorithm must be adjusted accordingly.

### 5.2. A Python Implementation

```python
def binary_search(a: list[int], target: int) -> int:
    """Requires a sorted non-decreasingly; returns an index or -1.

    Does not mutate a. Permits empty a and duplicate elements.
    """
    left, right = 0, len(a)  # Search interval [left, right)

    while left < right:
        mid = left + (right - left) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return -1
```

Suppose `a = [2, 4, 4, 7, 9]`. When searching for `4`, the algorithm can return `2`; this is a valid result even though `4` also appears at index `1`. When searching for `6`, the algorithm successively eliminates intervals that cannot contain `6` and returns `-1`.

Choosing the half-open representation `[left, right)` (inclusive of left, exclusive of right) is convenient because initially `right = len(a)` and the interval length is `right - left`. This is an **implementation detail**; the postcondition itself does not require callers to know how the interval is split.

### 5.3. Loop Invariant: What Always Holds During Execution?

A **loop invariant** is a proposition that holds **before each loop condition check** and is preserved across every iteration. For the algorithm above, a suitable invariant is:

1. `0 ≤ left ≤ right ≤ n`.
2. For every index **outside** `[left, right)`, the element there **cannot equal** `target`:

\[
\forall i\in[0,left)\cup[right,n):\ a[i]\ne target.
\]

We can argue in three steps:

**Initialization.** When `left = 0` and `right = n`, the search interval is the entire list; the outside region is empty, so the invariant holds.

**Maintenance.** If `a[mid] < target`, because the sequence is non-decreasing, all positions from `left` through `mid` have values smaller than `target`. Eliminating them by setting `left = mid + 1` is safe. If `a[mid] > target`, all positions from `mid` up to before `right` are greater than `target`; setting `right = mid` is safe. If equal, the function immediately returns a valid index.

**Termination.** If not found and the loop exits, then `left = right`, so the search interval is empty. The invariant states that no position contains `target`, so returning `-1` satisfies the postcondition.

To prove **loop termination**, consider the non-negative integer `right - left`. In each iteration that does not return, this quantity **decreases by at least 1**, so the loop cannot continue forever.

### 5.4. Complexity Is Another Commitment

Each iteration keeps at most roughly half the remaining elements, so the number of iterations is `O(log(n+1))`, including the case `n = 0`. No auxiliary arrays are allocated, so auxiliary memory is `O(1)`.

These statements carry **assumptions about the computation model**: accessing `a[mid]` and comparing two elements take constant time; for instance, `a` is an array or structure supporting efficient indexed access. If data resides in a sequential-access source or remote service, actual cost can differ markedly. Complexity does not replace functional postconditions, and functional postconditions do not prove complexity on their own.

## 6. Distinguishing Preconditions from Data Validation and Error Handling

Suppose an internal library has a binary search function. The contract can require callers to supply a sorted sequence. However, a **public API receiving user input** usually cannot simply assume callers always comply.

There are at least three design options, each carrying a different contract:

| Design | Precondition or behavior | Trade-off |
| --- | --- | --- |
| **Require sorted input** | Caller must maintain order; search is fast. | Requires callers to know and uphold the condition. |
| **Validate order before searching** | If unsorted, return descriptive error; if sorted, search. | Checking the whole sequence takes `O(n)`, changing overall cost. |
| **Sort automatically before searching** | Function accepts any sequence and searches a sorted copy. | Costs time/memory for sorting; indices in the copy are no longer original indices. |

The third option is particularly prone to contract bugs: if the user needs the **index in the original list**, returning an index from the sorted list is wrong even though the value was found.

### Errors Are a Branch of the Specification, Not a Forgotten Afterthought

There are two common ways to describe invalid data:

**Option A — precondition is the caller's responsibility.**

```text
search_sorted(a, target)
Pre:  a is sorted non-decreasingly
Post: returns a valid index or -1, does not modify a
If Pre is violated: the function makes no result guarantee under this contract
```

**Option B — the function publishes how it handles invalid inputs.**

```text
search_checked(a, target)
Pre:  a is a list of integers (not required to be sorted)
Post:
  - If a is sorted: returns a valid index or -1
  - If a is unsorted: raises/returns UnsortedInput error
  - Does not modify a in any case
```

Neither option is universally better: they serve different **responsibility boundaries**. In Python, `assert` statements are useful for internal invariants and catching bugs during development, but should not be relied on as the sole mechanism for validating untrusted data, because assertions can be disabled in optimized mode. Business validation should be implemented with explicit error-handling code.

## 7. Contracts for Stateful Operations: Money Transfers

Pure function contracts usually describe return values. Contracts for **state-mutating** operations must also describe system state before and after, while addressing concurrency and failure possibilities.

Suppose a service `transfer(source, destination, amount)` transfers money between two accounts in the same system. We use integers in the **smallest currency unit** to avoid binary floating-point rounding errors; unit details and numeric bounds must be agreed on upfront.

Let `B_s` and `B_d` be balances before the operation; `B'_s` and `B'_d` be balances after; and `m` be the transfer amount.

### 7.1. Conditions for a Successful Transfer

A successful case requires source and destination accounts to exist, be distinct, share a supported currency, `m > 0`, and `B_s ≥ m`. On success, the postcondition can be:

\[
B'_s=B_s-m,\qquad B'_d=B_d+m.
\]

\[
B'_s+B'_d=B_s+B_d.
\]

In addition, balances of unrelated accounts remain unchanged, and the transaction is recorded per the system's accounting rules. The sum equality is a **conservation invariant** of this internal transfer example; it would need revision if business rules charge fees, convert currencies, or introduce external cash flows.

### 7.2. Insufficient Funds Is a Valid Case to Handle

For user-facing APIs, it is better to specify the failure branch explicitly rather than implicitly requiring the caller to check sufficient funds beforehand. Illustrative contract:

| Case | Returned result | Permitted state change |
| --- | --- | --- |
| Valid input, sufficient funds, operation completes | `Success` | Deduct `m` from source and credit `m` to destination consistently. |
| Valid input, insufficient funds | `InsufficientFunds` | Account balances unchanged. |
| Invalid account ID, self-transfer, or invalid amount | `InvalidRequest` | Account balances unchanged. |

Separating **success cases** from **business-error cases** makes the contract easier to use and test. It also avoids ambiguous handling such as silently transferring less than the requested amount.

### 7.3. Postconditions Must Hold Under Concurrent Requests

Suppose an account has 100 units and concurrently receives two requests to transfer 80 units each. If both processes read balance 100 before writing, both may think funds are sufficient. Checking `B_s ≥ m` in application code **does not automatically preserve** the invariant under write contention.

At the database level, the system may need **transactions**, locking mechanisms, or conditional updates strong enough to prevent lost updates and negative balances. Correctness must be evaluated over observable states in a concurrent environment, not just single sequential invocations.

A high-level responsibility diagram:

```mermaid
flowchart TD
    A[Receive transfer request] --> B{Valid input?}
    B -- No --> X[Return InvalidRequest, keep balances unchanged]
    B -- Yes --> C[Start consistent transaction operation]
    C --> D{Sufficient balance at update time?}
    D -- No --> E[Abort operation, return InsufficientFunds]
    D -- Yes --> F[Debit source and credit destination]
    F --> G{Changes saved successfully?}
    G -- Yes --> H[Complete, return Success]
    G -- No --> I[Roll back per transaction mechanism or report appropriate error]
```

The diagram illustrates the **desired contract**, not a substitute for verifying atomicity and isolation mechanisms of a specific DBMS.

### 7.4. Networks Can Make Outcome Status Uncertain

Suppose the server has saved the transaction successfully, but **the response is lost**. The client only sees a timeout and does not know whether the command executed. Therefore, "timeout" cannot be inferred as "money was not transferred."

A service contract often needs to specify **safe retries**, such as accepting a request identifier (`idempotency key`) and allowing transaction status lookup. Preventing duplicate commands on retry is a commitment **spanning API, storage, and network**, which cannot be guaranteed by the `B_s - m` postcondition alone.

This is why moving from an isolated algorithm to a real system requires extending specifications for error outcomes, side effects, concurrency, and uncertain responses.

## 8. Invariants: The Bridge from Contract to Solution

An **invariant** is a property maintained at clearly defined points in time. It relates closely to preconditions and postconditions, yet has its own scope:

| Invariant type | Scope where it holds | Example |
| --- | --- | --- |
| **Loop invariant** | Before each loop condition check, after maintenance steps. | No index outside the search interval contains the target. |
| **Data structure invariant** | At the boundaries of public operations on the structure. | Declared size of a set equals the number of elements actually managed. |
| **Object / business invariant** | In published valid states. | Non-negative balance if the product forbids overdrafts. |
| **System invariant** | At states or observation points specified by the contract. | A completed transfer does not lose money between two internal accounts. |

An invariant need not hold at **every single machine instruction**. For instance, inside a transaction, the system may debit first and credit second before committing. What matters is whether intermediate states are exposed to other processes and could lead to violating commitments. Therefore, when writing invariants, also specify the **observation boundary**.

A standard loop-proof template is:

1. **Initialization:** invariant holds before the first iteration.
2. **Maintenance:** assuming the invariant holds before an iteration, show it still holds after that iteration.
3. **Termination:** combine the invariant with the stopping condition to deduce the postcondition.
4. **Progress:** find a lower-bounded quantity that decreases (or upper-bounded quantity that increases) each iteration to argue termination.

Writing good invariants helps detect off-by-one indexing bugs, empty cases, double counting, or lost data right during algorithm design.

## 9. Composing Contracts to Build Larger Programs

A system has multiple components: reading requests, validating data, executing business logic, saving results, and building responses. If each part has a contract, reasoning about their composition becomes much easier.

Suppose `parse_score(text)` guarantees: on success, `score` is an integer in `[0,100]`. The next step `grade(score)` requires precondition `0 ≤ score ≤ 100` and returns a rating under defined rules.

Because the **success postcondition of the first step** guarantees the **precondition of the next step**, the two steps can be chained safely along the success path. If `parse_score` can return an error, the program must branch and must not call `grade` with an error value.

In program logic, the sequential composition rule has the form:

\[
\frac{\{P\}\ C_1\ \{R\}\qquad\{R\}\ C_2\ \{Q\}}
{\{P\}\ C_1;C_2\ \{Q\}}.
\]

The practical check to make is: **does the preceding step genuinely guarantee everything the following step requires?**

Matching data types alone is not enough. A function returning `int` might emit `-1` to signal an error, while the next function expects values from 0 to 100. Algebraic types (e.g., `Success(value) | Error(reason)`), stricter types, and static checkers can clarify contracts, yet they do not replace defining the meaning of values.

## 10. Turning Specifications into Tests

Specifications give us a basis for designing **test cases**, rather than trying a few convenient inputs. For binary search, a contract-based test table could be:

| Input `a` | `target` | What to check |
| --- | ---: | --- |
| `[]` | 3 | Return `-1`, no out-of-bounds access. |
| `[5]` | 5 | Return `0`. |
| `[5]` | 2 | Return `-1`. |
| `[2,4,4,7,9]` | 4 | Return `1` **or** `2`, do not mutate array. |
| `[2,4,4,7,9]` | 6 | Return `-1`. |
| `[-5,-1,0,8]` | -1 | Return index `1`. |
| `[9,2,5]` | 2 | **Outside precondition**; if handling is needed, extend contract. |

Good tests check **postcondition propositions** instead of pinning one specific answer when the contract permits multiple outcomes. Example:

```python
def check_search_contract(a: list[int], target: int) -> None:
    # Only use for a sorted non-decreasingly.
    original = a.copy()
    result = binary_search(a, target)

    assert a == original                         # Does not mutate input
    if result == -1:
        assert all(value != target for value in a)
    else:
        assert 0 <= result < len(a)
        assert a[result] == target
```

We can run this check across many randomly generated **pre-sorted** lists, with targets both inside and outside the list. This is a form of **property-based testing**. It catches edge cases more easily than hardcoding a few answers, though passing tests is **not a formal proof** that the algorithm is right for all inputs.

For the transfer operation, different tests are needed:

- Success: source balance decreases by exact amount, destination increases by exact amount, sum is conserved.
- Insufficient funds or invalid input: state unchanged.
- Two requests contending for balance: do not produce a state violating invariants.
- Retry after lost response: does not create extra transactions beyond the request-ID contract.

Concurrency and network tests require appropriate setups/environments; a pure unit test can rarely verify all of those guarantees.

## 11. Common Specification Mistakes

### Mistake 1: Writing preconditions that are too weak

"Take a list and binary search it" omits the **sorted list** condition. The algorithm can return wrong results with no obvious warning. Fix this by stating the ordering relation directly in the contract.

### Mistake 2: Writing postconditions that merely repeat the function name

"`calculateAverage` returns the average" fails to clarify empty inputs, missing data, or weights. Fix this using formulas, validity domains, and edge-case definitions.

### Mistake 3: Omitting frame conditions

"Find data" does not imply permission to re-sort the input list. Fix this by adding "do not mutate input data" or explicitly publishing side effects.

### Mistake 4: Confusing testing with proof

A thousand passing examples do not guarantee correctness for every input. Fix this by combining testing, invariants, edge-case reasoning, and proofs when higher assurance is required.

### Mistake 5: Ignoring termination and resources

A program can run forever, or produce right results yet fail to finish on large data. Fix this by stating termination requirements and performance/resource limits when they are part of the need.

### Mistake 6: Thinking single-function success guarantees whole-system success

Two correct additions/subtractions do not guarantee two database updates commit atomically; server processing success does not guarantee the client receives the response. Fix this by adding contracts at **database, process, network, and UI boundaries** where risks arise.

## 12. Practical Workflow for Writing Contracts

When given a new problem, you can follow this workflow:

1. **State the goal:** what result must be produced, for whom, and what does it mean?
2. **Define state and data domains:** inputs, units, ranges, representation, whether data can be empty/duplicate/missing?
3. **Write preconditions:** what must callers guarantee; what does the system check itself?
4. **Write postconditions per outcome:** success, not found, business error, technical error; specify state that must remain unchanged.
5. **Define invariants:** properties that must always hold at defined boundaries.
6. **Select algorithm or design:** only after knowing which propositions must be satisfied.
7. **Reason about correctness and termination:** use invariants, edge cases, and progress variants where suitable.
8. **Test with counterexamples:** empty inputs, duplicates, boundary values, high volume, network errors, concurrent access.
9. **Record non-functional commitments:** time, memory, consistency, timeouts, or data freshness if they affect solution acceptance.

A reusable short contract template:

```text
Operation name:
Purpose:
Inputs / types / units:
Preconditions:
Success outcomes and postconditions:
Failure outcomes and postconditions:
State / data that must not change:
Invariants to preserve:
Environment assumptions (if any):
Performance / resource limits (if any):
Boundary examples and verification method:
```

Not every small exercise needs the full template written out. However, if you skip a section, it should be because that section is **irrelevant to the question at hand**, not because you overlooked a constraint of the problem.

## 13. Self-Assessment Exercises

**Exercise 1 — Computing an average.** Design a contract for `average(scores)`, where `scores` is a list of scores from 0 to 10. Define preconditions, postconditions, and empty-list handling. You may choose either approach: forbid empty lists via precondition or publish an error result when empty. Pay attention to floating-point numbers and expected precision.

**Exercise 2 — Finding the minimum element.** For a list-scanning algorithm that finds the minimum value, write a loop invariant for the variable storing the smallest value seen so far. What precondition is needed if the function returns only a single number? If you want to accept empty lists, how does the contract change?

**Exercise 3 — Marking a to-do item.** The function `markDone(taskId)` may be called twice in a row or retried after a timeout. Design postconditions so marking complete is not "toggled back" by duplicate requests. Define behavior when the task ID does not exist.

**Exercise 4 — Composing two operations.** The function `parseAge(text)` returns an integer on successful parsing; `allowRegistration(age)` requires age in the interval from 0 to 120. Is the condition "`parseAge` returns an integer" sufficient to call `allowRegistration`? Which step's contract needs strengthening, or what extra check is needed?

### Reference Solutions

- **Exercise 1:** If preconditions require a non-empty list, all scores belong to `[0,10]`; postcondition is the sum of scores divided by count without mutating the list. If empty is permitted, return a dedicated error/no-result status instead of dividing by 0. The specification should state tolerance or rounding if applicable.
- **Exercise 2:** After processing `k ≥ 1` elements, variable `best` equals the minimum of the first `k` elements. If the function returns only one value, a non-empty list is needed; if empty is permitted, return `None` or a defined error outcome.
- **Exercise 3:** Re-marking an already completed task keeps it completed; two requests with the same ID must not produce unintended side effects. A non-existent ID requires a defined error result.
- **Exercise 4:** Not sufficient: the integer could be negative or greater than 120. We must guarantee `0 ≤ age ≤ 120` before the second call, either by strengthening `parseAge`'s postcondition on the success branch or by adding an explicit check.

## 14. Key Takeaways

**Preconditions** state what must hold *before starting*; **postconditions** state what must hold *after completing per contract*; **invariants** help explain what must be maintained *during execution or at observable boundaries*. Good contracts also specify data that must remain unchanged, error cases, and when needed, resource limits or multi-process behavior.

When building a solution, write contracts clear enough that someone else can **spot a faulty implementation** without guessing the author's intent. That clarity connects computational thinking and logic to algorithm proofs, program testing, and reliable system operation.
