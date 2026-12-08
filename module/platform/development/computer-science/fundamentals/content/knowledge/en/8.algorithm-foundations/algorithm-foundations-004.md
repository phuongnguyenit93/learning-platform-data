# Sequential Execution, Selection, and Iteration

A purchase-checkout program may have to read unit prices, check quantities, compute totals, evaluate free-shipping conditions, and perform the same workflow across many orders. On the surface this looks like a single job, yet how the program operates depends on three foundational control structures:

- **Sequence:** executing steps in a defined order.
- **Selection:** deciding which branch to execute based on a condition.
- **Iteration:** executing a block of operations multiple times while or until a specified condition is satisfied.

These three structures form the foundation for describing and implementing most structured algorithms. They connect computational thinking with propositional logic, operations on data, invariants, complexity, and how programs handle requests from operating systems, networks, or databases. What matters is not merely remembering `if` and `for` syntax, but knowing **how state changes, why a branch is chosen, what makes a loop stop, and what result is guaranteed**.

## 1. From Problem Specification to Control Flow

An **algorithm** is a finite set of rules and computational steps defined clearly enough to solve a class of problems. When writing a program, we must clarify:

1. **Input:** what initial values or states are provided?
2. **Output:** what does the result mean, and to what value domain does it belong?
3. **Precondition:** what must be true of the data before execution?
4. **Postcondition:** if execution succeeds, what must be true of the result and state?
5. **Control flow:** which step runs first, which condition selects a branch, and which operation repeats?

For example, specifying a function that sums `n` integers does not merely say "add the numbers." We need to know whether `n` can be 0, whether integers can be negative, whether the sum is allowed to overflow data types, and whether the input list is mutated. Only then do we choose an appropriate control flow.

### Program State

**State** consists of the current values that affect subsequent steps: variables, array elements, file read positions, database records, or error flags. An assignment statement `x = x + 1` in Python means **compute a new value from the old value and assign it back to `x`**, not the algebraic equation `x=x+1`.

Example:

```python
x = 2
x = x + 3
x = x * 2
print(x)  # 10
```

We can trace step by step:

| Step | Operation | `x` after step |
| --- | --- | ---: |
| Initialize | `x = 2` | 2 |
| Update | `x = x + 3` | 5 |
| Update | `x = x * 2` | 10 |

Reversing the order of the two updates yields a different result: starting from `x=2`, multiplying by 2 first and then adding 3 produces 7. That is why **execution order** must be part of the solution.

## 2. Sequential Execution: When Steps Depend on Each Other

**Sequential execution** is the mechanism of running statements in a prescribed order, with each step using the state produced by preceding steps. In simple procedural code, the next statement runs when the previous one completes normally, unless a control transfer occurs such as `return`, an exception, or a non-terminating call.

Example computing total amount in **integer VND units**:

```python
unit_price = 25_000
quantity = 3

subtotal = unit_price * quantity
discount = 5_000
total = subtotal - discount

print(total)  # 70000
```

The sequence here is:

```text
Receive unit price and quantity
          |
          v
Compute subtotal = unit_price * quantity
          |
          v
Determine discount
          |
          v
Compute total = subtotal - discount
          |
          v
Return result
```

`total` cannot be computed properly before `subtotal` and `discount` are known, unless the expression is rewritten in an equivalent way. **Data dependencies** determine necessary ordering, whereas independent operations can be reordered if observable behavior does not change.

### Distinguishing Expressions from Side Effects

Pure computations like `a+b` only produce a value. By contrast, operations like writing a file, sending an HTTP request, or updating a database have **side effects**: they alter state outside the function.

Example:

```text
1. Write result to database
2. Send notification "Saved successfully"
```

If the order is reversed, the user might receive a notification before the data is actually saved. If saving fails, sending a false notification creates an inconsistency. Thus, sequencing matters both inside algorithms and in system workflows.

However, **statement order within a single process does not by itself guarantee atomic transactions**. For multiple related writes, transaction mechanisms, error handling, and rules defining when success is confirmed are also required.

## 3. Selection: Branching Based on Logical Conditions

**Selection** lets a program execute different steps depending on a conditional expression. In two-valued logic, a condition evaluates to **true** or **false**.

For example, a store offers free shipping if the order subtotal is **200,000 VND or more**:

```python
subtotal = 230_000

if subtotal >= 200_000:
    shipping_fee = 0
else:
    shipping_fee = 30_000

payable = subtotal + shipping_fee
print(payable)  # 230000
```

The condition `subtotal >= 200_000` determines the branch. If `subtotal=200_000`, the condition is still **true**. Choosing `>=` instead of `>` determines the exact behavior at the boundary value.

### Control Diagram of a Selection

```mermaid
flowchart TD
    A["Have valid subtotal"] --> B{"subtotal >= 200000?"}
    B -- "True" --> C["shipping_fee = 0"]
    B -- "False" --> D["shipping_fee = 30000"]
    C --> E["payable = subtotal + shipping_fee"]
    D --> E
    E --> F["Return payable"]
```

The diamond denotes a **decision point**; after the two branches, control flow rejoins. With this `if/else` structure, exactly one of the two blocks executes.

### `if`, `elif`, and `else`

When there are multiple classification tiers, an ordered branch chain can be used:

```python
def classify_score(score: int) -> str:
    if not 0 <= score <= 100:
        raise ValueError("Score must be in [0, 100]")
    if score >= 85:
        return "Excellent"
    elif score >= 70:
        return "Good"
    elif score >= 50:
        return "Pass"
    else:
        return "Fail"
```

Conditions are checked top to bottom. As soon as a matching branch is selected, remaining branches in that chain are skipped. `score >= 85` must be checked **before** `score >= 70`; if reversed, a score of 90 would fall into the "Good" branch.

| Score | First True Branch | Result |
| ---: | --- | --- |
| 49 | None of the thresholds above | Fail |
| 50 | `score >= 50` | Pass |
| 70 | `score >= 70` | Good |
| 85 | `score >= 85` | Excellent |
| 100 | `score >= 85` | Excellent |
| 101 | Outside valid domain | Data error |

### Multiple Independent `if`s vs. an `if/elif` Chain

Independent `if` statements can **all execute**, whereas `if/elif/else` selects only one branch in the chain.

```python
flags = []
temperature = 39
humidity = 90

if temperature >= 38:
    flags.append("High temperature")
if humidity >= 85:
    flags.append("High humidity")

print(flags)  # Both alerts
```

If replaced with `if ... elif ...`, the program would keep only one alert even when both conditions are true. One must decide **whether cases are mutually exclusive** before choosing the syntax.

## 4. Boolean Conditions and Precedence Rules

A condition can combine comparisons using logical operators:

- `and`: true when **both** sides are true.
- `or`: true when **at least one** side is true.
- `not`: inverts true/false.

| `A` | `B` | `A and B` | `A or B` | `not A` |
| --- | --- | --- | --- | --- |
| False | False | False | False | True |
| False | True | False | True | True |
| True | False | False | True | False |
| True | True | True | True | False |

**Example:** allow a learner to open a quiz only when logged in **and** having course access:

```python
if is_logged_in and has_course_access:
    show_quiz()
else:
    show_access_message()
```

Using `or` here would require satisfying only one condition, potentially violating authorization rules.

### Operator Precedence and Parentheses

In Python, `not` has higher precedence than `and`, and `and` has higher precedence than `or`. Even so, with long conditions, parentheses should be added to express intent clearly:

```python
eligible = (age >= 18 and has_valid_id) or has_special_approval
```

This rule differs from:

```python
eligible = age >= 18 and (has_valid_id or has_special_approval)
```

For someone with `age=16`, `has_valid_id=False`, and `has_special_approval=True`: the first expression is true while the second is false. Merely adding or moving parentheses changes the **business rule**.

### Short-Circuit Evaluation

In Python, `and` and `or` may skip evaluating the right-hand side once the result is already determined. This is **short-circuit evaluation**.

```python
items = []
if items and items[0] == "admin":
    print("First element is admin")
```

Because `items` is empty, Python does not evaluate `items[0]`, avoiding an index error. A clearer explicit condition:

```python
if len(items) > 0 and items[0] == "admin":
    print("First element is admin")
```

One should not attach important side effects to the right-hand side and assume it **always runs**, because short-circuiting can skip it.

## 5. Iteration: Processing a Collection or Repeating Until a Goal

A **loop** is a structure that repeats a block of operations. A loop can be controlled by:

- **A fixed count or collection of elements:** e.g., processing each line in a list; commonly uses `for`.
- **A state condition:** e.g., continuing to search until the search interval is empty; commonly uses `while`.

### Iterating Over a Dataset with `for`

```python
scores = [7, 9, 6, 8]
total = 0

for score in scores:
    total = total + score

print(total)  # 30
```

The loop runs four iterations, each taking one element and updating `total`. Simply put, `total` is an **accumulator** variable.

| Iteration | `score` | `total` before pass | `total` after pass |
| ---: | ---: | ---: | ---: |
| 1 | 7 | 0 | 7 |
| 2 | 9 | 7 | 16 |
| 3 | 6 | 16 | 22 |
| 4 | 8 | 22 | 30 |

**Empty case:** if `scores=[]`, the loop body does not run at all and `total` stays 0. This makes sense for the sum of an empty set by standard convention, whereas the **arithmetic mean** of an empty set cannot be computed by dividing by 0 elements.

### Condition-Controlled Iteration with `while`

```python
balance = 23
step = 5

while balance >= step:
    balance -= step

print(balance)  # 3
```

Each iteration reduces `balance` by 5. The loop stops when `balance < 5`. If `step=0` without input validation, the condition remains true while `balance` does not change, putting the loop at risk of running forever.

For finding a remainder, using `balance % step` directly is cleaner when `step>0`; e.g., `23 % 5 == 3`. The loop above remains useful for understanding **loop mechanics and termination conditions**.

### Comparing `for` and `while`

| Situation | Clearer Structure | Reason |
| --- | --- | --- |
| Iterate over each item in a list | `for item in items` | Iteration count ties directly to available items. |
| Run exactly `n` times | `for i in range(n)` | Count is known; handles `n=0` too. |
| Repeat until convergence or stopping condition | `while condition` | Exact iteration count not known in advance. |
| Consume data until end-of-stream signal | `while` or `for` over data source | Must define when the source ends. |

`while` can express the behavior of `for`, and vice versa in convertible cases. Prefer the structure that makes **the stopping condition and changing data** easiest to inspect.

## 6. State, Invariants, and Loop Termination Conditions

A loop is trustworthy only when we understand what holds **before each iteration**, how it is maintained, and why the loop will terminate. Two supporting concepts are:

**Loop invariant:** a property that must hold at the condition-check point of every iteration, including at the start and when the loop exits.

**Progress measure (variant / ranking function):** a quantity with a lower bound that strictly decreases across non-terminating iterations, enabling an argument that there is no infinite loop under the stated assumptions.

### Example: Summing from 1 to `n`

Assume `n` is a non-negative integer. We want to compute:

\[
S(n)=1+2+\cdots+n=\frac{n(n+1)}{2}.
\]

A loop-based algorithm:

```python
def sum_first_n(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    total = 0
    i = 1
    while i <= n:
        total += i
        i += 1
    return total
```

At the start of each iteration, we can use the invariant:

\[
1\le i\le n+1,\qquad
total=\sum_{k=1}^{i-1}k=\frac{(i-1)i}{2}.
\]

**Initialization:** `i=1`, `total=0`, which equals the sum of zero elements.

**Maintenance:** if `i\le n`, add `i` to `total` then increment `i` by 1. Then `total` equals the sum from 1 to `i-1` for the next iteration.

**Termination:** the loop stops when `i>n`. Combined with the invariant `i\le n+1`, we have `i=n+1` and `total=n(n+1)/2`.

**Progress:** on each continuing iteration, the non-negative integer `n-i+1` decreases by 1; hence the loop stops in finitely many iterations.

If `n=0`, the loop does not run and returns 0, matching the formula. In Python, integers have arbitrary precision, yet if implemented with fixed-width numeric types in another language, **overflow** must be examined for large `n`.

The purpose of writing an invariant is not to decorate the explanation. It is a tool to verify that an algorithm handles every iteration properly, including **the first pass, the last pass, and the zero-pass case**.

## 7. Combining All Three Structures in a Practical Problem

A service log-processing program receives a list of request records. Each record has:

- `status` equal to `"ok"` or `"error"`;
- if `status == "ok"`, also `duration_ms`, a non-negative integer representing processing time;
- if `status == "error"`, the `duration_ms` field need not be present.

Requirement: count total requests, successes, errors, successful requests **slower than a threshold**, and the average duration of successful requests. If there are no successful requests, average is returned as `None`.

### 7.1. Specification Before Writing Code

Given list `R` of `n` records. Define:

\[
\begin{aligned}
S &= \#\{r\in R:r.status="ok"\},\\
E &= \#\{r\in R:r.status="error"\},\\
L &= \#\{r\in R:r.status="ok"\land r.duration\_ms>T\}.
\end{aligned}
\]

`T` is the given threshold, measured in milliseconds. Records whose duration **equals exactly `T`** are not counted as slow, because the specification uses `>`.

For valid data, the postconditions are:

\[
S+E=n,\qquad 0\le L\le S.
\]

If `S>0`:

\[
\text{average}=\frac{\sum_{r.status="ok"}r.duration\_ms}{S}.
\]

If `S=0`, do not divide by 0; the average result is `None`. The function does not mutate the input list or records.

### 7.2. Python Implementation

```python
def summarize_requests(records: list[dict], slow_threshold_ms: int = 200) -> dict:
    if type(slow_threshold_ms) is not int or slow_threshold_ms < 0:
        raise ValueError("Threshold must be a non-negative integer")

    success = 0
    errors = 0
    slow_success = 0
    sum_duration = 0

    for record in records:
        status = record["status"]

        if status == "error":
            errors += 1
        elif status == "ok":
            duration = record["duration_ms"]
            if type(duration) is not int or duration < 0:
                raise ValueError("Duration must be a non-negative integer")

            success += 1
            sum_duration += duration

            if duration > slow_threshold_ms:
                slow_success += 1
        else:
            raise ValueError("Invalid status")

    average = sum_duration / success if success > 0 else None

    return {
        "total": success + errors,
        "success": success,
        "errors": errors,
        "slow_success": slow_success,
        "average_success_ms": average,
    }


sample = [
    {"status": "ok", "duration_ms": 120},
    {"status": "error"},
    {"status": "ok", "duration_ms": 240},
    {"status": "ok", "duration_ms": 180},
    {"status": "error"},
]

print(summarize_requests(sample))
# {'total': 5, 'success': 3, 'errors': 2,
#  'slow_success': 1, 'average_success_ms': 180.0}
```

This is an illustrative example assuming `records` is a list of dictionaries with suitable fields. If a record is missing a key, Python may raise `KeyError`. An API accepting external data typically needs to validate record structure and specify error response types before calling the core processing function.

### 7.3. Identifying the Three Structures in the Function

| Structure | Location | Role |
| --- | --- | --- |
| Sequence | Initialize counters, iterate, compute average, return result | Steps are ordered and use prior results. |
| Selection | `if status == "error"` / `elif status == "ok"` | Choose processing rules depending on record type. |
| Nested selection | `if duration > slow_threshold_ms` | Check slowness only for successful records. |
| Iteration | `for record in records` | Process each record exactly once. |

With the five sample records, the results are `S=3`, `E=2`, `L=1`, total success duration `120+240+180=540`, and average `540/3=180` ms.

### 7.4. Invariant of the Log-Processing Loop

After processing the first `k` records:

1. `success` equals the number of `"ok"` records in the prefix of length `k`.
2. `errors` equals the number of `"error"` records in that same prefix.
3. `success + errors = k`.
4. `sum_duration` equals the sum of durations of processed successful records.
5. `slow_success` equals the number of successful records with duration `>T` in that prefix.

Initially `k=0` and all counters are 0, so the invariant holds. Each iteration increments exactly one of `success` or `errors` for a valid record while updating related totals. Thus the invariant is maintained. After scanning all `n` records, substituting `k=n` yields the desired postconditions.

This is a **counting and accumulation problem**: multiple statistics are computed in **a single pass**, without creating a separate intermediate list for each criterion.

## 8. Control-Transfer Operations: `break`, `continue`, and `return`

Basic structures can be extended with statements that alter when continuation occurs.

**`break`** exits the nearest enclosing loop. It is suitable when a result is already obtained and no further elements need checking:

```python
values = [2, 4, 7, 10]
found = False

for value in values:
    if value % 2 != 0:
        found = True
        break

print(found)  # True
```

**`continue`** skips the remainder of the current iteration and moves to the next:

```python
values = [3, -1, 5, -2]
total_nonnegative = 0

for value in values:
    if value < 0:
        continue
    total_nonnegative += value

print(total_nonnegative)  # 8
```

**`return`** ends the function call and returns a result. In a search function, one can return immediately upon finding the element:

```python
def first_index(values: list[int], target: int) -> int:
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


print(first_index([4, 7, 4], 4))  # 0
print(first_index([], 4))        # -1
```

Unlike `break`, `return` exits the **entire function**. Both can cause the algorithm to stop early, yet **postconditions** must still hold on every exit path.

In a `while` loop, using `continue` before the control-variable update step can cause an infinite loop:

```python
# Buggy example: do not run this snippet in practice without fixing.
i = 0
while i < 3:
    if i == 1:
        continue  # i never increments -> loops forever at i = 1
    i += 1
```

The safe approach is to ensure **every execution path** inside the loop body makes progress or terminates. One can also rewrite the condition to avoid unnecessary `continue` statements.

## 9. Nested Loops and Computational Cost

One loop can contain another. For instance, iterating over all pairs of indices `(i,j)` with `i<j`:

```python
def count_equal_pairs(values: list[int]) -> int:
    n = len(values)
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                count += 1
    return count


print(count_equal_pairs([1, 2, 1, 1]))  # 3
```

With `n` elements, the number of pairs checked is:

\[
(n-1)+(n-2)+\cdots+1=\frac{n(n-1)}{2},
\]

so time is `O(n^2)` if each comparison has constant cost. Auxiliary space of the counting method above is `O(1)`.

An alternative solution uses a dictionary counting occurrences seen so far:

```python
def count_equal_pairs_fast(values: list[int]) -> int:
    seen = {}
    count = 0
    for value in values:
        count += seen.get(value, 0)
        seen[value] = seen.get(value, 0) + 1
    return count
```

Upon encountering an element with value `v`, the number of new pairs with earlier elements equals the number of times `v` has already appeared. Assuming a hash function and dictionary operations with constant expected cost, this method takes **`O(n)` expected time** and **`O(u)` space**, where `u` is the number of distinct values. Hash table worst-case behavior can differ.

**Lesson:** the same problem can be solved using different combinations of sequence, selection, and iteration. Control structures give us the means to **express operations**; choosing the **algorithm and data structure** is what determines major costs.

### Why You Cannot Count Loops Just from Keywords

Code containing two loops each running `n` times **sequentially** takes around `2n` operations in total, which is `O(n)`. Meanwhile, two **nested** loops each running `n` times can produce `n^2` iterations. However, nested loops are not automatically always `O(n^2)`: bounds, stopping conditions, and per-iteration work determine the cost.

`break` may make some cases fast, yet if an input exists that forces a full scan, **worst-case** complexity must still account for full traversal.

## 10. Index Offsets and Edge Cases

Many algorithmic bugs stem not from the big idea, but from **loop boundaries** and **check ordering**.

### Off-by-One Errors

In Python, `range(n)` generates indices `0` through `n-1`. Thus:

```python
values = [10, 20, 30]

for i in range(len(values)):
    print(values[i])  # Correct: i = 0, 1, 2
```

The following accesses out of bounds:

```python
# Buggy example; raises IndexError at i == len(values).
for i in range(len(values) + 1):
    print(values[i])
```

If only elements are needed, `for value in values` is usually clearer and avoids manual index management.

### Empty Data Cases

A function computing an average via `total / len(values)` will divide by 0 if the list is empty. The specification must clarify whether to raise an error, return `None`, or follow a specific convention. There is no single universal answer for every domain.

### Condition Check Ordering

Suppose element `i` of an array needs to be examined. Safe condition:

```python
if 0 <= i < len(values) and values[i] > 0:
    print("Positive value")
```

In a language with short-circuit `and`, element access happens only when the index is valid. Reversing the two sides can cause an error before the index check runs.

### Mutating a List While Iterating

Deleting elements from the very list being traversed by index or iterator can skip elements that needed checking, alter order, or cause errors depending on the language. Usually one should construct a new result via filtering, or use an iteration structure with clear modification contracts.

### Integer Overflow and Floating-Point Values

A continuously incrementing counter on a fixed-width integer type can overflow, causing `i < n` not to progress as expected. Similarly, using `while x != target` where `x` is a floating-point number incremented by a small step may fail to terminate due to rounding error. One should choose stopping criteria based on **iteration limits or tolerances** when appropriate.

## 11. Distinguishing Correctness, Termination, and Efficiency

An algorithm may yield the right answer when it finishes, yet not always finish. An algorithm may always finish and be correct, yet be too slow on large data volumes. Those are three distinct questions:

| Aspect | Question | Reasoning Tool |
| --- | --- | --- |
| **Partial correctness** | If it terminates, is the result right? | Pre/postconditions, invariants, counterexamples |
| **Termination** | Is it guaranteed to exit loops on valid inputs? | Progress measure, iteration upper bound |
| **Complexity** | How much time/space does it take in terms of input size? | Operation counting, `O`, `\Theta`, `\Omega` notation when appropriate |

A familiar logical notation is the **Hoare triple**:

\[
\{P\}\;C\;\{Q\},
\]

with `P` as precondition, `C` as program, and `Q` as postcondition. This statement can express partial correctness: when `P` holds and `C` terminates normally, `Q` holds. To obtain total correctness, one must additionally argue that `C` terminates on inputs satisfying `P`.

In the problem of summing `1+\cdots+n`, the invariant helps prove the result, while `n-i+1` helps prove the loop progresses toward termination. Iteration-count analysis shows the loop algorithm runs `n` times—`O(n)` additions—whereas the direct formula `n(n+1)/2` needs only a constant number of operations if arithmetic on suitably sized integers is treated as constant cost.

One should not infer real-world performance solely from line count. A single database call inside a loop body can cost more than thousands of in-memory additions. When data is sufficiently large or strict response times are required, costs must be evaluated at the components actually used.

## 12. The Three Structures in Real Running Systems

`Sequence`, `selection`, and `iteration` describe **logical control flow**. When a program interacts with external components, factors such as timing, failures, concurrency, or latency introduce more possible execution paths.

### 12.1. Operating Systems and File Processing

To process a text file, a program may:

1. **Sequence:** open the file and prepare a counter variable.
2. **Iteration:** read and process each line.
3. **Selection:** skip blank lines, report errors, or record valid lines.
4. **Sequence:** close the file and return the result.

Example:

```python
def count_nonempty_lines(path: str) -> int:
    count = 0
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                count += 1
    return count
```

`with` ensures the file resource is released upon leaving the block, even if an exception occurs within the context manager's scope. However, opening the file can still fail due to missing file, insufficient permissions, or I/O errors. The specification must decide whether exceptions propagate or are converted into error results.

Line-by-line iteration avoids reading all content into one huge string, though speed still depends on disk, OS buffering, and character encoding.

### 12.2. Database Queries and the N+1 Problem

Suppose we need to display author names for 1,000 articles. A program might loop over the 1,000 articles and **run a separate query for each article**. Structurally, that is just one `for` loop, yet in practice it can issue **1,001 queries** when counting the initial query fetching the article list.

```text
Fetch list of 1,000 articles     -> 1 query
for each article:
    fetch article's author       -> 1 query per article
Total                            -> 1,001 queries
```

A `JOIN` query or a batched author-lookup query can reduce round trips to the database. Changing how data is fetched does not necessarily alter the business result, yet can dramatically reduce network and query latency.

In multi-user environments, updating the same records across different loops also requires **transactions, locks, or concurrency control rules** if invariants must hold. Statement ordering within one program **does not automatically guarantee** ordering and atomicity of operations from other processes.

### 12.3. Networking, Retries, and Bounded Loops

An HTTP request may fail transiently, return server-busy status, or time out. A program may choose to **retry**, yet must never design a loop without a stopping condition.

```text
max_attempts = 3
attempt = 0

while attempt < max_attempts:
    attempt = attempt + 1
    result = send_request()

    if result is successful:
        return result
    if result is permanent_failure:
        return error

return retry_exhausted
```

This is **pseudocode** illustrating control flow, not a complete network program. Real systems may add timeouts, backoff, jitter, recognition of retryable status codes, and cancellation hooks. The loop only guarantees **at most three calls** assuming each call eventually returns or times out; if `send_request()` itself hangs forever, a call-level timeout must be added.

**Watch out for side effects:** retrying an operation like "create order" can create duplicates if the server already processed it yet the response was lost. Therefore, adding a retry loop must be paired with an **idempotency** contract or status-lookup mechanism when effects must not be duplicated.

### 12.4. Code Sequence vs. External Concurrency

An execution thread may issue statement A before statement B, yet asynchronous tasks, other threads, or remote services may finish in a different order. In an `async` program, spawning a task does not mean waiting for it to finish right on that line.

For example, if an application launches two network requests in parallel, the order of **launch** lines is not necessarily the order of **responses**. When an algorithm requires a specific ordering relation, it must await results, synchronize state, or redesign so order does not affect correctness.

**Crucial point:** the three control structures are the foundation for expressing algorithms, yet safe system execution also depends on resource contracts, fault handling, and concurrency.

## 13. Testing and Tracing Control Flow

An effective learning technique is to **draw a step-by-step state table**, then create tests covering branches and edge cases.

### 13.1. Boundary Testing for Selection

For `classify_score` above, at a minimum test:

| Value | Expected | Reason |
| ---: | --- | --- |
| −1 | Input error | Below 0 limit |
| 0 | Fail | Valid lower bound |
| 49 | Fail | Just below Pass |
| 50 | Pass | Exactly at threshold |
| 69 | Pass | Just below Good |
| 70 | Good | Exactly at threshold |
| 84 | Good | Just below Excellent |
| 85 | Excellent | Exactly at threshold |
| 100 | Excellent | Valid upper bound |
| 101 | Input error | Exceeds bound |

These cases catch errors from using `>` instead of `>=` and misordering branches.

### 13.2. Loop Testing

For summation or list-processing functions, test:

- **0 elements:** loop does not run; is the initialized result sensible?
- **1 element:** is the first or last iteration missed?
- **Multiple elements:** does the accumulator update properly after every pass?
- **Duplicate data:** are elements accidentally dropped or double-counted against specification?
- **Boundary-adjacent data:** is there an index out-of-bounds or numeric overflow?
- **Invalid input:** handled cleanly or stuck in a loop?

Some testable properties for integer summation:

\[
\operatorname{sum}([])=0,
\]

\[
\operatorname{sum}(A+[x])=\operatorname{sum}(A)+x.
\]

The second property shows that appending an element to the end of a list must increase the sum by exactly that value. We can test across many different lists without manually precomputing every individual sum.

### 13.3. A `while` Loop Trace Example

Consider the pseudocode:

```text
i = 0
sum = 0
while i < 4:
    sum = sum + i
    i = i + 1
```

State table:

| Before pass | `i` | `sum` before | `sum` after | `i` after |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 0 | 1 |
| 2 | 1 | 0 | 1 | 2 |
| 3 | 2 | 1 | 3 | 3 |
| 4 | 3 | 3 | 6 | 4 |

When `i=4`, `i<4` is false so it stops, leaving `sum=6`. This loop computes `0+1+2+3`; mistakenly thinking it sums up to 4 is a **range-statement** or **boundary-condition** error.

### 13.4. Branch Coverage Does Not Equal Correctness Proof

Tests that exercise both `if` and `else` branches help catch bugs across different execution paths. However, **100% branch coverage** does not guarantee all value combinations or event orderings have been verified. One must check against specifications, invariants, edge cases, and environmental assumptions.

## 14. Practice Exercises

Try solving on your own before viewing the hints. Each exercise should state valid inputs, expected output, chosen control structure, and at least one edge case.

**Exercise 1 — Sequence.** Starting with `x=4`, execute `x=x+3` and `x=x*2` in order. What is the result? If reversed, how does the result change?

**Exercise 2 — Threshold.** Write `shipping_fee(subtotal)`: fee is 0 if `subtotal>=200000`, otherwise 30000. Input is a non-negative integer; negative input must raise an error. Test at 199999, 200000, and 200001.

**Exercise 3 — Compound Condition.** A learner can take an exam when logged in **and** having course access. Write the Boolean expression, and explain why `or` is wrong.

**Exercise 4 — Accumulation.** Step through:

```python
values = [2, 4, 1]
total = 0
for x in values:
    total += x * 2
```

What is the final `total`? What if `values=[]`?

**Exercise 5 — `while` Loop.** A loop starts at `i=1` and multiplies `i` by 2 on each pass until `i>=20`. List the values of `i` after each pass; prove it terminates.

**Exercise 6 — Fixing an Index Bug.** A program traverses `[5, 10, 15]` via `for i in range(len(a)+1)` and accesses `a[i]`. Identify the bug and give two appropriate fixes.

**Exercise 7 — Invariant.** Write the invariant for the algorithm summing 1 to `n` in Section 6. Explain what holds when the loop terminates.

**Exercise 8 — Classification.** A system has two independent alerts: temperature `>=38` and humidity `>=85`. Why is using `if ... elif ...` wrong when both are high?

**Exercise 9 — Counting Requests.** Using the sample data in Section 7, compute `total`, `success`, `errors`, `slow_success`, and `average_success_ms`. If the list is empty, what does the function return?

**Exercise 10 — Complexity.** Count pair comparisons in the two-loop approach of Section 9 for `n=5`. When `n` doubles and is large, by approximately what factor do comparisons grow?

**Exercise 11 — Retry.** Write pseudocode retrying a request at most three times on transient failures. State the termination condition and one risk if a data-creation request could be executed multiple times by the server.

### Hints and Solutions

**Exercise 1.** Original order: `(4+3)*2=14`. Reversed order: `4*2+3=11`. Variable updates are order-dependent.

**Exercise 2.**

```python
def shipping_fee(subtotal: int) -> int:
    if subtotal < 0:
        raise ValueError("Subtotal cannot be negative")
    return 0 if subtotal >= 200_000 else 30_000
```

Results at 199999, 200000, 200001 are **30000, 0, 0**, respectively.

**Exercise 3.** `is_logged_in and has_course_access`. Using `or` allows someone who is not logged in yet has access, or is logged in without access, through the condition gate.

**Exercise 4.** Values of `total` after each pass are `4,12,14`, so final is **14**. With an empty array, zero passes run; result is **0**.

**Exercise 5.** Starting from 1, values after passes are `2,4,8,16,32`. Since each pass multiplies by 2 with `i>0`, after finitely many passes `i>=20` is reached; for this bound, the loop stops at 32. One can use a quantity counting remaining doublings or reason via `i=2^k`.

**Exercise 6.** `range(len(a)+1)` produces index `len(a)=3`, outside `0,1,2`. Fix with `range(len(a))` or iterate directly via `for value in a`.

**Exercise 7.** Before each pass, `total` equals the sum of numbers from 1 to `i-1` and `1<=i<=n+1`. Upon stopping, `i=n+1` so `total=n(n+1)/2`.

**Exercise 8.** An `if/elif` chain selects at most one branch; both alerts can be true simultaneously. Use **two independent `if` statements**.

**Exercise 9.** Result: **total = 5**, **success = 3**, **errors = 2**, **slow_success = 1**, **average_success_ms = 180.0**. With an empty list, all counters are 0 and average is `None`.

**Exercise 10.** For `n=5`, pair count is `5*4/2=10`. When `n` roughly doubles for large `n`, the cost `n(n-1)/2` grows by roughly **fourfold**.

**Exercise 11.** Initialize `attempt=0`, loop while `attempt<3`; each pass increments `attempt`, calls service, and exits on success or permanent error. If three attempts finish without success, return a retry error. An order-creation request may have succeeded on the server with a lost response, so retries need an idempotency mechanism to avoid duplicate creation.

## 15. Self-Check List When Designing Algorithm Flow

1. **What inputs and outputs does the problem require?** Have I stated valid ranges, units, and error cases?
2. **Is step ordering necessary?** Do any calculations or side effects depend on earlier results?
3. **Are conditions written accurately?** Have I checked `<` vs. `<=`, `>` vs. `>=` at boundary values?
4. **Are conditions mutually exclusive or independent?** Should I use `if/elif` or multiple `if`s?
5. **Do Boolean expressions mean the right thing?** Have parentheses, `and`/`or`, and short-circuiting been checked?
6. **Over what domain does the loop run?** Are there 0-iteration, 1-iteration, or empty-data cases?
7. **What ensures the loop progresses?** Do all loop paths update the required state?
8. **Is there an easily stated invariant?** After `k` iterations, what quantities must hold?
9. **Do all exit paths satisfy the postcondition?** Including `break`, `continue`, `return`, and exceptions?
10. **Is the cost acceptable?** Have nested loops, data structures, queries, and network calls been considered?
11. **What errors can the environment cause?** I/O, timeouts, full buffers, concurrent access, retries, and numeric overflow?
12. **Have edge cases and counterexamples been tested?** Are there state tables or tests covering rare branches too?

**Sequential execution** determines how state transforms step by step; **selection** expresses condition-based decisions; **iteration** processes multiple elements or sustains work until a stopping condition is met. These three structures suffice to express many foundational algorithms, yet a reliable solution also needs **clear specifications, appropriate invariants, termination reasoning, and cost evaluation in the real runtime environment**. Combining those skills lets us write programs that are understandable, testable, and more predictable in operation.
