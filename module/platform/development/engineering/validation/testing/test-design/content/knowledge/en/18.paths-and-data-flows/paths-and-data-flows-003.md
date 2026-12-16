# Loops with Zero, One, Many Iterations and Bounds

A loop is a control structure that repeats a group of operations until data is exhausted, a stopping condition is satisfied, or a limit is reached. Loop defects often do not appear on typical datasets, instead hiding at boundary points: an empty collection, a single element, the last element, maximum iteration count, or an exact stopping condition.

A test that only runs the flow with many elements can miss defects when there is no data. A test that only runs with an empty collection can miss state-update bugs after the first iteration. Therefore, test design should proactively cover **zero, one, many iterations, and loop bounds**. This is a simple yet effective way to catch off-by-one errors, skipped or duplicated elements, premature or late termination, and non-terminating loops.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, these cases turn dataset-processing rules, business flows, and stopping conditions into test cases with clear inputs, expected results, and traceability. This lesson focuses on selecting iteration counts, testing bounds, tracking data flow across iterations, and verifying proper loop termination.

## 1. Loops and execution counts

A loop executes its *loop body* repeatedly according to a condition or a collection of elements. The number of times the loop body executes can be:

- **Zero (0):** the condition prevents entering the loop, or the dataset has no elements.
- **One (1):** there is only one element, or the condition becomes false right after the first execution.
- **Many:** there are two or more iterations; data and state must be processed consistently across iterations.
- **At bounds:** the iteration count or dataset size sits just below, exactly at, or above the specified limit.

The iteration count is not always equal to the number of input elements. A loop may skip elements via `continue`, stop early via `break`, return from the function, encounter an exception, or process only elements matching a filter. Thus, clarify whether you are measuring how many times the loop body runs, how many elements are inspected, how many elements succeed, or how many external service calls are made.

### Why both 0, 1, and many are needed

| Count | Commonly detected risks | Example |
|---|---|---|
| 0 | Mishandling empty collection, accessing first element when no data exists, not returning default result | Empty transaction list |
| 1 | Initialization bugs, first-iteration updates, stopping condition, and single-element handling | One line item in a cart |
| Many | Accumulation errors, stale leftover state, duplicate/skipped elements, ordering, and cross-iteration interactions | Multiple line items or result pages |
| Lower/upper bounds | `<`/`<=` comparison errors, retry limits, indexing, and capacity | Exact maximum allowed count |

The "many" case should have enough elements to observe state carried from one iteration to the next. There is no need to use millions of elements merely to prove a loop runs multiple times; load and performance testing have their own goals.

## 2. Identifying what is being iterated

Before designing tests, describe the unit of iteration. It could be:

- Elements in an array, list, set, or query result.
- Retry attempts of an operation.
- Result pages or data batches.
- Time steps, cycles, or events in a stream.
- Individual records in a transaction or lines in a file.
- Tree nodes, graph edges, or states in a journey.

The unit of iteration determines how data is created and counted. For example, a page of 20 items may be processed in one page-loop iteration and 20 inner item-loop iterations. Writing only "the loop runs 20 times" leaves the reader unsure whether that refers to the outer or inner loop.

### Explicitly record the unit and iteration count

For each loop to test, document:

1. What is the unit of iteration?
2. What is the data source or condition controlling the loop?
3. What is the expected iteration count in each test?
4. Are any elements filtered, skipped, or causing early termination?
5. What are the minimum, maximum, or timeout limits?
6. Which results need to be verified after each iteration and after the entire loop?

For example: "Process a list of 3 transactions" must specify whether 3 items are traversed, 3 processing calls are made, or only 2 transactions are accepted after one is rejected.

## 3. Loop types and how to create 0, 1, and many cases

### Pre-test loops (`while`)

The condition is checked before each execution of the loop body. If the condition is false initially, the loop body runs 0 times.

```python
while has_next():
    item = next_item()
    process(item)
```

Cases:

- 0 times: `has_next()` returns `False` from the start.
- 1 time: exactly one element exists; after processing, `has_next()` returns `False`.
- Many times: multiple elements exist and the condition only becomes false after the last element.
- Non-terminating: the condition stays true or the control state is never updated.

### Post-test loops (`do-while`)

The loop body executes before checking the condition, so it always runs at least once.

```c
do {
    process_next();
} while (has_next());
```

With this structure, you cannot create a 0-iteration body execution merely by making the initial condition false. If business rules allow doing nothing on an empty set, the condition must be checked before entering `do-while` or a different structure must be used. Testing an empty set is especially important because it could still call `process_next()` once and access nonexistent data.

### Count- or index-based loops (`for`)

Loops often rely on a counter or index range:

```python
for index in range(len(items)):
    process(items[index])
```

If `items` is empty, `range(0)` creates no iterations. If there is one element, the only valid index is 0. With multiple elements, indices must run from 0 to `len(items) - 1`.

### Element-based loops (`for-each`)

```python
for item in items:
    process(item)
```

This style is usually easier to read and less prone to index bugs, yet still needs tests for empty lists, single elements, multiple elements, duplicates, invalid elements, and collections modified during traversal.

### Nested loops

```python
for group in groups:
    for item in group.items:
        process(group, item)
```

The inner loop count depends on each group. There may be empty groups, single-element groups, and multi-element groups. If the outer loop runs 0 times, the inner loop does not run either. If the outer loop runs many times while some groups are empty, total inner executions are not simply the product of the two set sizes.

## 4. Baseline case set: 0, 1, and many iterations

For a loop iterating over a collection of elements, start with three size classes:

| Test condition | Input elements | Expected traversal count | Objective |
|---|---:|---:|---|
| Empty set | 0 | 0 | Verify empty result and no element access |
| Single element | 1 | 1 | Verify initialization, processing, and termination after the sole element |
| Multiple elements | 3 or more | Matches element count if no filtering/early exit | Verify accumulation, ordering, and state across iterations |

These three cases are a starting point, not total coverage. Supplement with limits, `break`/`continue` branches, mid-loop failures, and relevant data rules.

### Example: summing line items

```python
def total_amount(items):
    total = 0
    for item in items:
        total += item.price * item.quantity
    return total
```

Baseline tests:

| ID | Input | Expected result |
|---|---|---:|
| SUM-00 | `[]` | `0` |
| SUM-01 | `[{price: 100, quantity: 2}]` | `200` |
| SUM-MANY | `[{price: 100, quantity: 2}, {price: 50, quantity: 3}, {price: 20, quantity: 1}]` | `370` |

The multi-element case verifies that the sum accumulates across iterations. Additional tests can check quantity 0, large values, malformed elements, or rounding rules if part of the function's contract.

### Example: filtering elements before processing

```python
for order in orders:
    if order.is_valid:
        submit(order)
```

An input collection may be non-empty while the number of `submit` calls is still 0 if all orders are invalid. Distinguish:

- Number of times the loop iterates over `orders`.
- Number of times `is_valid` is evaluated.
- Number of `submit` calls.
- Number of orders recorded successfully.

Tests must measure the exact metric tied to the requirement.

## 5. Testing iteration bounds

When a loop has a limit `L`, test values around that limit:

\[
L-1,\quad L,\quad L+1
\]

If the allowed domain includes 0 or 1, cover them per the rules as well. For a minimum limit `M`, notable values are usually `M-1`, `M`, and `M+1` if they belong to the input domain or must be rejected.

Example: an API allows processing up to 100 records per batch:

| Record count | Expectation |
|---:|---|
| 0 | Handle per empty-collection policy; create no extraneous operations |
| 1 | Accept one valid record |
| 99 | Accept if other conditions pass |
| 100 | Accept at the exact limit |
| 101 | Reject or split batches per contract; do not silently drop records |

Not every limit behaves identically. One system might reject 101 records, while another automatically splits them into multiple batches. Expected results must come from the contract.

### Input size limits differ from iteration limits

Distinguish two concepts:

- **Input limit:** maximum number of elements accepted.
- **Iteration limit:** number of times a process is allowed to execute, such as retry count or pages read.

If a batch has 101 elements and the system processes in batches of 100, there may be two batch-loop iterations and 101 item-loop iterations. Do not use a single number to describe both.

## 6. Catching off-by-one errors

An *off-by-one* error occurs when a loop executes one more or one fewer time than specified by the rule. Common causes are confusing `<` and `<=`, wrong index initialization, or updating counters before/after processing.

Faulty example:

```python
for index in range(0, len(items) + 1):
    process(items[index])
```

With `n` elements, valid indices are `0` to `n - 1`. The loop above attempts to access `items[n]` on the last iteration.

Correct example:

```python
for index in range(0, len(items)):
    process(items[index])
```

Or use `for item in items` to avoid manual index management.

### Index verification table

For a 0-indexed list of `n` elements:

| Size | Valid indices | What to verify |
|---:|---|---|
| 0 | None | Do not access `items[0]` |
| 1 | `0` | Sole element is processed exactly once |
| 2 | `0, 1` | Both first and last elements are processed |
| n | `0` to `n-1` | Nothing skipped and `n` is never accessed |

If 1-based indexing or 1-indexed pagination APIs are used, explicitly document the convention and test the conversion between internal and public indices.

### Testing both sides of a condition

For `while index < limit`, include tests that make the condition true and tests that make it false. For boundaries, use `index = limit - 1`, `index = limit`, and corresponding inputs. Do not test only a large case, because it may miss defects right at the equality boundary.

## 7. Loop entry conditions and exit conditions

A loop typically has:

- An entry or continuation condition.
- State updated inside the loop body.
- An exit condition or early-stop instruction.
- Possibly a count or time bound to guarantee termination.

When designing tests, identify what flips the condition from true to false. If no step updates the controlling data, the loop can run forever.

### Testing an initially false condition

This creates the 0-iteration case for `while` or pre-test loops. Verify:

- The loop body does not execute.
- No side effects allowed only inside the loop occur.
- The empty result or initial state is returned properly.
- No unnecessary data accesses or service calls occur.

### Testing a condition turning false after the first iteration

Prepare data or state so the loop body runs once, after which the stopping condition triggers. Verify the first element is fully processed and no second iteration happens.

### Testing a condition turning false after many iterations

Prepare multiple elements or transition states. Verify every element is handled properly, state updates correctly, and the loop stops immediately after completing the final condition.

### Testing early termination

For `break`, `return`, or exceptions, place the stopping condition at:

- The very first element.
- A middle element.
- The last element.
- Absent from the entire dataset.

This catches cases where the loop skips elements that should have been processed after a point or continues processing after reaching the stopping condition.

## 8. Testing `break`, `continue`, and `return`

Control statements inside a loop cause the actual processing count to differ from the input element count.

### `break`: exit the loop immediately

```python
for item in items:
    if item.is_target:
        result = item
        break
```

Tests should place the target element at the beginning, middle, end, and absent from the list. Verify the correct result and that elements after the target are not processed.

### `continue`: skip the rest of the current iteration

```python
for item in items:
    if not item.is_valid:
        continue
    process(item)
```

Tests need a collection with alternating valid and invalid elements, invalid elements at the start/end, and the case where all elements are skipped. Verify valid elements are not missed and counters/totals only update for processed elements.

### `return`: exit the function, not just the loop

```python
def find_item(items, target):
    for item in items:
        if item.id == target:
            return item
    return None
```

Tests should cover finding at the beginning, middle, end, and not finding. Beyond the return value, verify that post-loop operations are neither erroneously skipped nor unintentionally executed.

### Exceptions inside a loop

If processing an element can raise an exception, determine the policy:

- Stop the whole loop and report failure.
- Record the element error and continue to the next element.
- Retry the current element.
- Roll back already-processed elements within the same transaction.
- Save progress state to resume later.

Do not check only that the exception is thrown. Verify that previously processed data, the failing element, and subsequent elements end up in the states mandated by policy.

## 9. Testing data accumulated across iterations

A common bug is initializing or updating an accumulator variable in the wrong place. Example:

```python
def total(items):
    total_value = 0
    for item in items:
        total_value += item.amount
    return total_value
```

If `total_value = 0` is placed inside the loop, every iteration overwrites the prior result and the function returns only the last element's value. A single-element case would still pass, so testing 0, 1, and many elements helps expose this defect.

### Data-flow patterns to verify

- **Initialization:** counters, sums, result lists, and initial state are set properly before the loop.
- **Read:** each iteration fetches the right next element or event.
- **Transformation:** data is normalized or calculated properly.
- **Update:** accumulated state changes properly after each iteration.
- **Write:** results are saved or emitted the right number of times.
- **Termination:** the final result reflects all processed elements per policy.

### Loop invariants

For a summing loop, an invariant can be: after processing the first `k` elements, the sum variable equals the sum of those exact `k` elements.

\[
total_k = \sum_{i=0}^{k-1} amount_i
\]

After finishing `n` elements, the result must equal the sum of all processed elements. For a filtering loop, the sum or result list includes only elements matching the condition.

Instrumentation to verify invariants after every iteration in production code is not always needed. Unit tests, traces, spies, or intermediate checks in a test harness can be used when suitable.

## 10. Loops with empty, null, and filtered data

An empty collection (`[]`) and an absent value (`null`/`None`) are two distinct inputs. An API may define `[]` as a valid collection with zero items, while `null` is invalid input or means "not provided."

Examples:

| Input | Possible meaning | What to verify |
|---|---|---|
| `[]` | List exists with zero elements | Loop runs 0 times and empty result is right |
| `null` | List not provided | Reject, use default, or treat as empty per contract |
| Single-element list | Exactly one item | Processed exactly once |
| Multi-element list | Multiple items | No skips/duplicates and correct order if required |
| List of only filtered-out items | Source data exists but zero remain after filtering | Processing count may be 0 |
| List with mixed valid items | Subset is processed | Only qualifying elements are processed |

### Distinguish source size from filtered size

Suppose there are 5 transactions, of which only 2 are `PENDING`. The outer loop may iterate 5 times while the payment-submission operation is called only 2 times. Tests must clarify whether the requirement specifies traversal count or processed-transaction count.

### Testing data modified during iteration

If a loop removes or adds elements in the very collection it is iterating over, elements can be skipped or processed twice depending on the data structure and language. Determine the supported behavior:

- Iterating over a fixed snapshot.
- Iterating over a live mutable collection.
- Building a separate result list and updating afterward.
- Using an iterator/cursor with specific consistency rules.

Tests should verify whether newly added elements are processed in the same pass or the next pass, whether deleted elements are still processed, and whether ordering is preserved.

## 11. Nested loops and execution counts

With two nested loops, the inner loop body's execution count can depend on each outer element.

```python
for group in groups:
    for item in group.items:
        process(group, item)
```

Representative scenarios:

| Outer loop | Inner subsets | What to verify |
|---|---|---|
| 0 times | No groups | Element processing never called |
| 1 time | Empty group | Inner loop runs 0 times |
| 1 time | Group with 1 item | Inner loop runs 1 time |
| 1 time | Group with many items | Every item in the group is processed |
| Many times | Every group empty | No element processing, yet outer loop still runs |
| Many times | Groups of varying sizes | Total operations equal the sum of items across groups |

Do not use only cases where all groups have the same number of elements. Data containing empty, single-element, and multi-element groups helps detect cross-loop dependency bugs, such as accumulators declared in the wrong scope.

### Avoiding combinatorial explosion

With multi-level nested loops, testing every size combination is unnecessary. Select meaningful cases:

- Outer loop 0, 1, and many times.
- Inner loop 0, 1, and many times.
- Subsets of differing sizes.
- Total element limits or nesting depth bounds.
- Early stops in inner and outer loops.
- Cumulative effects across multiple groups.

When item counts create too many combinations, use equivalence partitioning, boundary values, and risk analysis to select the test set.

## 12. Pagination and batch-processing loops

*Pagination* and batch processing are common loop patterns in business systems.

### Pagination

A process may fetch next pages until no data or cursor remains. Cases to consider:

- No results: 0 data pages or one empty page response per contract.
- One page with one element.
- One page with multiple elements.
- Element count less than page size.
- Exactly equal to page size.
- One element more than page size.
- Element count evenly divisible by page size.
- Final page partially filled or empty.
- Repeated or non-advancing cursor.

Example with page size 20:

| Total records | Expected data pages | Checkpoints |
|---:|---:|---|
| 0 | 0 or 1 empty page per API | Does not loop infinitely when no next cursor exists |
| 1 | 1 | Sole record appears once |
| 19 | 1 | Last page has fewer than max size |
| 20 | 1 | Exact page size |
| 21 | 2 | Second page has exactly 1 record |
| 40 | 2 | Count divisible by page size |
| 41 | 3 | Last page has exactly 1 record |

A contract may return a final empty page to confirm end-of-data, or supply `has_next=false`/empty cursor to stop immediately. Tests must follow the API's exact rule and verify no records are duplicated or skipped across pages.

### Batch processing

If the system processes up to `B` records per batch, verify:

- 0 records.
- 1 record.
- `B-1`, `B`, `B+1` records.
- More than one full batch.
- A smaller final batch.
- Errors at the first, middle, and last record of a batch.
- Retrying a batch after failure and ensuring no duplicate processing.

Determine the transaction boundary: does a batch succeed or fail atomically, or is each record committed independently? Expected results for processed count, error count, and resumability must reflect that policy.

## 13. Retry loops and retry limits

Retry loops repeat an operation upon transient failures. This is a high-risk area because it can cause duplicate calls, amplify load, or retry indefinitely.

Example:

```python
for attempt in range(1, max_attempts + 1):
    result = call_service()
    if result.success:
        return result
    if not result.retryable:
        break

raise ServiceUnavailable()
```

### Distinguishing total attempts from retries

Two definitions are frequently confused:

- `max_attempts = 3`: up to 3 total calls, including the initial attempt.
- `max_retries = 3`: potentially 1 initial call plus up to 3 retries, totaling 4 calls.

Configuration names alone are not enough to infer meaning. Confirm the contract and explicitly state the actual call count in expected results.

### Retry test matrix

Assume the rule is at most 3 total attempts:

| ID | Outcome of each call | Expected call count | Final outcome |
|---|---|---:|---|
| RETRY-01 | Succeeds on first attempt | 1 | Success |
| RETRY-02 | Attempt 1 transient failure, attempt 2 succeeds | 2 | Success |
| RETRY-03 | First two attempts transient failure, attempt 3 succeeds | 3 | Success |
| RETRY-04 | All 3 attempts transient failure | 3 | Stop and report error per contract |
| RETRY-05 | Non-retryable error on first attempt | 1 | Stop and return appropriate error |

If configuration allows 0 attempts, determine whether that means not calling the service or still making one initial attempt. Such cases usually indicate a need for clearer naming and configuration definitions.

### Testing backoff and deadlines

If retries have increasing wait times, verify:

- Initial wait duration and growth schedule.
- Maximum wait cap.
- Total duration does not exceed business deadlines.
- No retry after expiration or request cancellation.
- Jitter if required by design.

Use fake clocks or mocked schedulers to test timing. Avoid tests that sleep for long real durations or depend on machine load. When testing deadlines, specify how an attempt falling exactly at or past the deadline is handled.

### Retries must be safe against side effects

If a call was processed by the service but the response was lost, a retry may resend the same request. Tests must verify idempotency keys or equivalent mechanisms prevent duplicate transactions, orders, or financial impacts.

## 14. Testing loops with changing data conditions

A loop condition can depend on data updated inside the loop body. Verify that control data is updated properly and stale versions are not used.

Example:

```python
while queue:
    job = queue.pop(0)
    process(job)
```

Tests must verify:

- Initially empty queue: 0 iterations.
- Queue with one job: 1 iteration then finishes.
- Queue with many jobs: all processed in order per contract.
- A job enqueues another job: determine whether the new job runs in the same pass.
- Failing job: determine whether it is requeued, sent to dead-letter, or stops the loop.
- Consumer cannot fetch jobs: ensure stopping or timeout mechanisms exist.

If a loop reads from an unbounded queue or stream, "many" does not mean consuming everything. Define stopping conditions, duration bounds, cancellation tokens, or batch limits.

## 15. Non-terminating loops and progress conditions

A loop risks non-termination if the condition stays true, the counter does not change, or subsequent data makes no progress.

Faulty example:

```python
index = 0
while index < len(items):
    process(items[index])
    # Missing index += 1
```

The loop keeps processing the first element and never terminates when the list is non-empty.

### Identifying the progress condition

A loop may need a decreasing *loop variant* or changing state that moves toward termination. Examples:

- Index increments by one after each item.
- Remaining unprocessed items decrease.
- Remaining attempts decrease.
- Cursor advances to the next position.
- Current time moves toward the deadline.

Tests must verify real progress. Setting a timeout alone does not prove the loop works properly; a timeout merely protects the test from hanging.

### Testing with controlled timeouts

For loops that wait on events, use finite timeouts and deterministic wait conditions. When a timeout occurs, record:

- Final state.
- Iteration or polling count.
- Last cursor/offset or element ID.
- Start/end timestamps.
- Related logs and correlation IDs.

Do not use overly long timeouts that stall test suites, nor overly short ones that flake under normal environment variance. Thresholds must come from SLAs or testing limits.

## 16. Ordering, uniqueness, and exactly-once processing

When a loop processes multiple items, getting the total count right is not enough. One element could be processed twice while another is skipped, leaving the total count equal to expectations.

For inputs with unique identifiers, verify:

- Each ID is processed the exact number of times required by contract.
- No ID is skipped.
- No ID is duplicated if exactly-once processing is required.
- Ordering is preserved if business rules require sequential order.
- If processed in parallel, final results remain accurate and invariants hold.

For example, with input `[A, B, C]`, checking only that call count equals 3 is insufficient. Verify the processed ID set is `{A, B, C}`, and order is `[A, B, C]` when ordering matters.

### Parallel processing vs. sequential processing

A loop may dispatch items across multiple workers. Completion order can then differ from input order. Expected results must distinguish:

- Dispatch order.
- Processing start order.
- Completion order.
- Result write order.

Require ordering only when the business contract specifies it. Even when running concurrently, verify no duplicates, no dropped items, and no resource-limit violations.

## 17. Designing test cases from iteration counts

A loop test case must describe initial input state, expected loop-body execution count, termination mechanism, and observable results.

### Test case template

| Field | What to record |
|---|---|
| Test ID | Unique test case identifier |
| Requirement / rule | Dataset-processing, retry, or limit rule |
| Loop / iteration unit | Which loop and what object each iteration processes |
| Initial data | Element set, count, or initial state |
| Expected count | 0, 1, many, or specific boundary value |
| Continuation condition | Entry/continuation condition |
| Stopping condition | Data exhausted, limit reached, `break`, timeout, or failure |
| Per-iteration action | Read, transform, write, service call, or state update |
| Expected result | Final value, call count, processed items, and state |
| Invariants | Conditions that must hold during and after the loop |
| Evidence | Logs, item IDs, counters, requests, and post-processing state |

### Example test cases for an invoice-processing loop

Suppose each invoice has a list of line items and the system computes the total before saving.

| ID | Line count | Description | Expected result |
|---|---:|---|---|
| INV-00 | 0 | Invoice with no line items | Reject or return total 0 per rule; do not save invalid invoice if prohibited |
| INV-01 | 1 | One valid line item | Total equals exact line amount |
| INV-MANY | 3 | Multiple lines with differing quantities and unit prices | Total equals sum of lines; each line counted once |
| INV-BOUND-1 | B-1 | One line under the limit | Accept if other conditions pass |
| INV-BOUND | B | Exact line limit | Accept at the limit |
| INV-BOUND+1 | B+1 | One line over the limit | Reject or handle per contract; no silent line loss |

In the table, `B` is the configured or specified line limit. Real tests must state the concrete value of `B` and reproducible data.

### Per-iteration tracking table template

| Iteration | Item/ID | Pre-condition | Action | Post-state | Outcome |
|---:|---|---|---|---|---|
| 1 | `item-A` | Valid | Process A | Processed | Success |
| 2 | `item-B` | Invalid | Skip per rule | Unprocessed | Rejected |
| 3 | `item-C` | Valid | Process C | Processed | Success |

Tracking tables distinguish traversal count from successful processing count and pinpoint which iteration failed.

## 18. Loop test design workflow

1. **Identify the loop and iteration unit.** State whether iterating elements, pages, batches, events, or attempts.
2. **Identify entry and stopping conditions.** Document initial conditions, continuation conditions, `break`, `return`, timeouts, or limits.
3. **Define baseline iteration counts.** Prepare 0, 1, and many iterations matching the loop construct.
4. **Define bounds.** Choose values just below, exactly at, and just above limits; separate input bounds from execution-count bounds.
5. **Analyze data flow.** Check initialization, reads, transformations, updates, writes, and accumulation across iterations.
6. **Add control branches.** Place `break`, `continue`, `return`, or failures at the beginning, middle, end, and absent cases.
7. **Test special data.** Empty collections, `null`, invalid items, duplicates, post-filter sets, and data modified during iteration.
8. **Test nested loops or pagination.** Select meaningful size combinations and verify total element counts.
9. **Test retries and progress.** Determine max call counts, backoff, deadlines, idempotency, and termination conditions.
10. **Define oracles.** Record iteration count, processed ID set, ordering, final state, and invariants.
11. **Document test cases and evidence.** Link to requirements, data, iterations, and expected results.
12. **Review risks.** Prioritize bugs causing data loss, duplicate processing, limit breaches, unintended costs, or infinite loops.

## 19. Common mistakes

- **Testing only many elements.** Misses empty and single-element cases.
- **Confusing an empty set with `null`.** Both inputs can carry different contracts.
- **Not distinguishing traversal count from processing count.** Filtering, `continue`, and `break` make those numbers differ.
- **Checking only output count.** One item could be duplicated while another is lost.
- **Omitting `L-1`, `L`, `L+1` boundaries.** Easily misses `<`/`<=` bugs and wrong limits.
- **Not testing an initially false condition.** A `while` loop might need 0 iterations while tests only run when the condition is true.
- **Using `do-while` while expecting 0 iterations.** The loop body always runs at least once.
- **Initializing accumulator variables in the wrong scope.** Results get overwritten on every iteration.
- **Not testing early termination.** The loop may process extra items after reaching its target.
- **Unbounded retries or miscounted attempts.** Can overload systems and duplicate operations.
- **Waiting in real time during tests.** Slow, flaky, and hard-to-reproduce tests.
- **Relying solely on timeouts to detect infinite loops.** Fails to verify progress conditions or correct results.
- **Not defining transaction boundaries in batches.** Unclear whether data committed partially or atomically.
- **Assuming completion order matches input order.** False under parallel execution.
- **Not recording IDs and per-iteration traces.** Hard to spot dropped, duplicated, or mid-loop failing items.

## 20. Pre-execution self-review

Before handing off loop test cases, confirm:

- Specific loops and iteration units are defined.
- 0, 1, and many cases suitable for the loop construct exist.
- For `do-while` loops, the fact that the body always runs at least once is accounted for.
- Lower/upper limits and near-boundary values are tested.
- Entry, continuation, and stopping conditions are clear.
- `break`, `continue`, `return`, and exceptions are tested where applicable.
- Empty, `null`, post-filter, duplicate, and mutated-during-traversal data are distinguished.
- Counters, accumulators, and state update accurately across iterations.
- Traversed, processed, and succeeded element counts are measured separately when needed.
- Nested loops, pagination, batches, or retries have clear bounds and oracles.
- Evidence confirms no drops, no duplicates, and proper ordering when required.
- Mechanisms exist to detect lack of progress or non-termination with suitable timeouts.
- Each test case includes data, expected results, oracle source, and traceability links.

Covering loops with zero, one, many, and boundary cases helps uncover defects hidden in typical data flows. When the iteration unit, stopping condition, accumulated state, and actual processing count are accurately defined, teams can design concise tests capable of verifying data traversal, batch processing, pagination, and retries accurately.
