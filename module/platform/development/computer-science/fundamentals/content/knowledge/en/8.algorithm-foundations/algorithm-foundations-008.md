# Sequential Traversal, Searching, and Result Accumulation

When a system receives a list of orders, network events, or quiz scores, the questions are usually concrete: "Are there any orders needing processing?", "Where is the first order meeting the threshold?", "How many orders have been paid?", "What is total revenue?". Before reaching for complex data structures, we can answer many such questions with a foundational technique: **traversing each element in order, checking conditions, and updating results**.

The three core operations of this lesson are **sequential traversal**, **linear search**, and **accumulation**. Understanding them helps construct clear algorithms, prove correctness, estimate complexity, and recognize when database queries, indexing, or stream processing are more effective than loading an entire dataset into memory.

## Learning Objectives

After this lesson, you will be able to:

1. Describe a sequential traversal loop via pseudocode, diagrams, and code; distinguish element, index, and traversal order.
2. Design searches for the first matching element, existence checks, and finding all elements satisfying a condition.
3. Accumulate quantities such as counts, sums, min/max values, and result lists.
4. Choose appropriate initial values and update rules for **accumulator variables**, especially on empty lists.
5. Prove correctness using **loop invariants**, termination conditions, and reasoning over processed prefixes.
6. Analyze **O(n)** time and **O(1)** or **O(k)** space, distinguishing early-stopping searches from aggregations that must inspect all inputs.
7. Recognize common pitfalls when data is missing, duplicated, unordered, or sourced from databases and APIs.

## 1. Running Problem: Order Aggregation

A store has a list of six orders in **the order the system must process them**. Each order has an ID, status, and amount in Vietnamese Dong (VND).

| Position (from 0) | Order ID | Status | Amount (VND) |
| ---: | --- | --- | ---: |
| 0 | DH001 | PAID | 250,000 |
| 1 | DH002 | PENDING | 950,000 |
| 2 | DH003 | PAID | 700,000 |
| 3 | DH004 | PAID | 500,000 |
| 4 | DH005 | CANCELLED | 300,000 |
| 5 | DH006 | PAID | 125,000 |

In this lesson, by convention:

- **PAID:** paid; **PENDING:** awaiting payment; **CANCELLED:** cancelled.
- Only **PAID** orders count toward **total paid amount**.
- A "high-value" order is a **PAID** order with amount **500,000 VND or more**.
- Each row represents a distinct order; order IDs are unique in the sample data.
- List ordering is predetermined. "First" means **appearing earliest in traversal order**, not automatically earliest payment timestamp.
- Amounts are **non-negative integers**; this problem excludes refunds, discounts, taxes, or status changes after data retrieval.

We want to obtain:

| Question | Expected Result |
| --- | --- |
| Is there a PAID order ≥ 500,000? | Yes |
| First PAID order meeting threshold? | DH003 |
| Number of PAID orders? | 4 |
| Total amount of PAID orders? | 1,575,000 VND |
| List of PAID order IDs meeting threshold, preserving order? | [DH003, DH004] |
| PAID order with largest amount? | DH003, 700,000 VND |
| Average amount per PAID order? | 393,750 VND |

These results serve as **hand-computed answers** to verify the algorithm against. Clarifying inputs, conditions, and output types is mandatory before writing code.

## 2. What Is Sequential Traversal?

**Sequential traversal** means examining elements of a dataset in a defined order, typically from start to finish. On a list of `n` elements:

~~~text
FOR EACH element IN list:
    PROCESS(element)
~~~

Each iteration processes **one current element** and may read or update an **accumulated state**. The algorithm finishes after passing the last element, unless an **early-stop** branch triggers.

### 2.1. Traversing by Element or by Index?

Two ways to write it in Python:

~~~python
numbers = [7, 4, 9]

# Traverse values directly.
for number in numbers:
    print(number)

# Traverse when position is also needed.
for index, number in enumerate(numbers):
    print(index, number)
~~~

Traversing by value prints 7, 4, 9 in order; traversing with `enumerate` yields pairs (0, 7), (1, 4), (2, 9).

- **Current value** suffices for summing, conditional counting, or filtering.
- **Index** is needed when position is required, adjacent elements are accessed, or values are replaced in place.
- For Python lists, valid indices run from **0 to n − 1**, when `n > 0`. Looping over `range(n)` never accesses index `n`.

In other languages, indexed access can depend on the data structure. Traversing a linked list by following node pointers differs from array indexing, even though the idea "inspect each element" is the same.

### 2.2. `for`, `while`, and Termination Conditions

~~~python
numbers = [7, 4, 9]

index = 0
while index < len(numbers):
    print(numbers[index])
    index += 1
~~~

In this example, `index` increases from 0 to 3. Before accessing each element, `index < len(numbers)` guarantees the index stays valid. Forgetting `index += 1` can cause an infinite loop; using `<=` can access out of list bounds.

For a finite list whose size does not change during traversal, the number of **unprocessed** elements decreases by one on each iteration; that is a **decreasing variable** proving loop termination.

### 2.3. General Processing Flow

~~~mermaid
flowchart TD
    A["Initialize index and results"] --> B{"Elements left?"}
    B -- "No" --> Z["Return result"]
    B -- "Yes" --> C["Read current element"]
    C --> D["Check condition"]
    D --> E["Update results if needed"]
    E --> F["Advance to next element"]
    F --> B
~~~

This diagram works for searching, counting, filtering, and summing. Different operations mainly vary in their **condition** and **state-update rules**.

## 3. Linear Search: Finding an Element Satisfying a Condition

**Linear search** checks elements one by one until finding an element satisfying a **predicate**, or finishing the scan without a match.

For orders, the predicate is:

\[
\operatorname{match}(o) =
(o.\text{status}=\text{PAID})
\land(o.\text{amount}\ge 500000).
\]

### 3.1. Finding the First Matching Element

~~~text
FIND_FIRST(list, condition):
    FOR EACH element IN list:
        IF condition(element):
            RETURN element
    RETURN NOT_FOUND
~~~

In the example: DH001 misses the threshold; DH002 has a high amount yet **is not paid**; DH003 satisfies both conditions so it is returned. Traversal can **stop immediately at DH003** when only the first matching element is needed.

### 3.2. Checking Existence

If only asking "Does a matching order exist?", the output is Boolean:

~~~python
def any_paid_high_value(orders, threshold_vnd):
    for order in orders:
        if order.status == "PAID" and order.amount_vnd >= threshold_vnd:
            return True
    return False
~~~

One valid instance suffices to prove **Yes**. Conversely, to answer **No** via sequential traversal, one must inspect **every** element that could possibly satisfy the condition.

### 3.3. Finding One Element Differs from Finding All

| Requirement | Result | Can Stop at First Match? |
| --- | --- | :---: |
| Does any matching order exist? | True/False | Yes, once found |
| What is the first matching order? | One order or none | Yes |
| How many matching orders exist? | Integer | No, if exact count needed |
| List all matching orders | List | No |
| Matching order with largest amount | One optimal order | No, unless a proof/bound permits stopping |

This distinction arises constantly when turning a **natural-language prompt** into an algorithm: "find one" and "find all" require different stopping rules.

### 3.4. Not-Found Case

If no element satisfies the condition, the algorithm should return a clear **not-found indicator**, such as `None` in Python. Avoid picking an arbitrary value like 0 or empty string if those could also be valid answers.

If the output must be an **order ID** rather than an order object, specify clearly how not-found is signaled and how empty IDs are handled. In an API, an optional result type or explicit status response can be used instead of relying on sentinel codes.

## 4. Accumulating Results: Counting and Summing

An **accumulator** variable holds a summary of processed elements. On each pass, we update it according to a consistent rule.

### 4.1. Conditional Counting

Initialize `count = 0`; for each PAID order, increment `count` by 1:

~~~text
count ← 0
FOR EACH order IN list:
    IF order.status = PAID:
        count ← count + 1
RETURN count
~~~

On the example table, `count` increments at DH001, DH003, DH004, and DH006, finishing at **4**.

**Why start at 0?** Before traversing, no matching element has been seen. After processing a prefix of `i` elements, `count` must equal **the number of PAID elements in the first `i` elements**. This is a **loop invariant**.

### 4.2. Conditional Summing

Initialize `total = 0`; for each PAID order, add its amount:

~~~text
total ← 0
FOR EACH order IN list:
    IF order.status = PAID:
        total ← total + order.amount
RETURN total
~~~

The result is \(250000+700000+500000+125000=1575000\) VND.

`total` satisfies the invariant: after processing `i` elements, it equals **the sum of amounts of all PAID orders among those `i` elements**. Initially an empty prefix sums to 0, so the initialization is right.

### 4.3. Computing the Average: Needs Both Sum and Count

The average of PAID orders is computed from two accumulators:

\[
\operatorname{avg}=
\frac{\operatorname{total}}{\operatorname{count}}
\quad\text{when }\operatorname{count}>0.
\]

With sample data:

\[
\operatorname{avg}=\frac{1575000}{4}=393750\text{ VND}.
\]

If `count = 0`, division is **undefined**. The specification must state whether to return `None`, report "no paid orders," or follow another business rule. **Never silently return 0 as if it were the true average.**

## 5. Filtering Elements and Accumulating into a List

**Filtering** retains elements satisfying a condition. In the example, we want the list of IDs of PAID orders with amount 500,000 VND or higher:

~~~text
high_value_ids ← empty list
FOR EACH order IN input order:
    IF order.status = PAID AND order.amount ≥ 500000:
        APPEND order.id to end of high_value_ids
RETURN high_value_ids
~~~

Result: `["DH003", "DH004"]`.

### 5.1. Why Does the Result List Preserve Order?

We **traverse input in order** and **append** qualifying elements to the end of the result list. Thus relative order of elements is preserved. This is **stable filtering**.

If the output is merely a **count** or **sum**, traversal order does not change the mathematical answer under exact arithmetic and clean data. Yet for a **filtered list**, **first element**, or **string concatenation**, order is part of the specification.

### 5.2. Memory Needed to Store Results

If **k** elements are kept in the result list, that list requires **O(k)** storage slots, with \(0\le k\le n\). If only counting qualifying elements without storing them, **O(1)** auxiliary space suffices for the counter.

When processing huge data, storing the entire result in memory is not always necessary: items can be **streamed out one by one** or written in batches, provided the downstream consumer handles them.

## 6. Accumulating Maximum, Minimum, and Best Position

Finding the **maximum** or **minimum** element is also a single traversal. Unlike summation, initialization requires care because 0 is not always valid.

### 6.1. Finding the Largest PAID Order

~~~text
best ← NONE
FOR EACH order IN list:
    IF order.status ≠ PAID:
        SKIP order
    IF best is NONE OR order.amount > best.amount:
        best ← order
RETURN best
~~~

Output is **DH003, 700,000 VND**.

Using `best = None` initially handles the case with **no PAID orders**. Initializing `best_amount = 0` and updating only when strictly greater than 0 would miss a valid 0-amount order; if negative values are permitted, initializing at 0 fails even more obviously.

### 6.2. Distinguishing Maximum Value from Maximizing Object

- **Maximum value:** returns the largest amount.
- **Argmax:** returns the **order** achieving the largest amount.

In the example, maximum value is 700,000 VND, while argmax is DH003. If two orders tie for highest amount, specify whether to return the **first occurrence**, **last occurrence**, or **all tied orders**.

The pseudocode above uses `>`, not `>=`, so it keeps the **first maximizing order in traversal order**. That is a deliberate design choice, not a universal rule for every system.

### 6.3. Why Must We Scan Everything When Finding a Maximum?

If the list has no extra ordering constraints, the very last element could be the largest. Seeing 700,000 at DH003 does not prove there is no 900,000 order at the end. Therefore, linear-scan extremum finding must inspect **every eligible element** before concluding.

## 7. A Single Pass Can Compute Multiple Results Simultaneously

We can scan the six orders **once** and simultaneously:

- Count PAID orders.
- Sum PAID amounts.
- Find the first PAID order meeting the threshold.
- Filter all PAID order IDs meeting the threshold.
- Find the PAID order with the largest amount.

### 7.1. Combined Pseudocode

~~~text
INPUT: order_list, threshold T
REQUIRE: all orders valid; T is a non-negative integer

paid_count  ← 0
paid_total  ← 0
first_high  ← NONE
high_ids    ← []
max_paid    ← NONE

FOR EACH order IN order_list:
    IF order.status ≠ PAID:
        CONTINUE to next order

    paid_count ← paid_count + 1
    paid_total ← paid_total + order.amount

    IF order.amount ≥ T:
        APPEND order.id to high_ids
        IF first_high is NONE:
            first_high ← order

    IF max_paid is NONE OR order.amount > max_paid.amount:
        max_paid ← order

IF paid_count > 0:
    average ← paid_total / paid_count
ELSE:
    average ← NONE

RETURN accumulated results and average
~~~

**Note:** `first_high` is assigned only the first time the condition is met. Without the "is NONE" check, later matches would overwrite it, breaking the meaning of "first."

### 7.2. Single-Pass Flowchart

~~~mermaid
flowchart TD
    A["Take next order"] --> B{"PAID order?"}
    B -- "No" --> Z["Next order"]
    B -- "Yes" --> C["Increment count; add to total"]
    C --> D{"Amount >= threshold?"}
    D -- "Yes" --> E["Append ID to high_ids;<br/>save first_high if unset"]
    D -- "No" --> F["Keep threshold results"]
    E --> G{"Has best?<br/>New order > best?"}
    F --> G
    G -- "Yes" --> H["Update max_paid"]
    G -- "No" --> I["Keep max_paid"]
    H --> Z
    I --> Z
~~~

Combining saves extra full passes over the list when multiple metrics are needed at once. However, if only **finding the first order** is needed, a dedicated search function can **stop early**, whereas the general aggregation algorithm must scan to the end to finalize sums, filtered lists, and maxima.

## 8. Complete Python Program

The code below uses `dataclass` to represent orders cleanly, `int` for VND amounts, and `None` to denote "not found" or "undefined." This is **one implementation** of the pseudocode, not the sole definition of the algorithm.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    status: str
    amount_vnd: int


@dataclass(frozen=True)
class Summary:
    paid_count: int
    paid_total_vnd: int
    first_high_value: Order | None
    high_value_ids: list[str]
    max_paid: Order | None
    average_paid_vnd: float | None


def summarize_orders(orders: list[Order], threshold_vnd: int) -> Summary:
    if type(threshold_vnd) is not int or threshold_vnd < 0:
        raise ValueError("Threshold must be a non-negative integer")

    paid_count = 0
    paid_total = 0
    first_high = None
    high_ids = []
    max_paid = None

    for order in orders:
        # In a real app, validate external input as well.
        if (
            not isinstance(order.order_id, str)
            or not order.order_id.strip()
            or order.status not in {"PAID", "PENDING", "CANCELLED"}
            or type(order.amount_vnd) is not int
            or order.amount_vnd < 0
        ):
            raise ValueError("Invalid order data")

        if order.status != "PAID":
            continue

        paid_count += 1
        paid_total += order.amount_vnd

        if order.amount_vnd >= threshold_vnd:
            high_ids.append(order.order_id)
            if first_high is None:
                first_high = order

        if max_paid is None or order.amount_vnd > max_paid.amount_vnd:
            max_paid = order

    average = paid_total / paid_count if paid_count else None

    return Summary(
        paid_count=paid_count,
        paid_total_vnd=paid_total,
        first_high_value=first_high,
        high_value_ids=high_ids,
        max_paid=max_paid,
        average_paid_vnd=average,
    )


orders = [
    Order("DH001", "PAID",      250_000),
    Order("DH002", "PENDING",   950_000),
    Order("DH003", "PAID",      700_000),
    Order("DH004", "PAID",      500_000),
    Order("DH005", "CANCELLED", 300_000),
    Order("DH006", "PAID",      125_000),
]

summary = summarize_orders(orders, threshold_vnd=500_000)

print(summary.paid_count)                   # 4
print(summary.paid_total_vnd)               # 1575000
print(summary.first_high_value.order_id)    # DH003
print(summary.high_value_ids)               # ['DH003', 'DH004']
print(summary.max_paid.order_id)            # DH003
print(summary.average_paid_vnd)             # 393750.0
~~~

The function checks **basic format** of each order and the threshold, yet assumes list elements truly have `Order` structure and order IDs do not duplicate per business rules. If the system must guarantee **each order is counted only once**, check ID uniqueness or rely on a data source enforcing uniqueness; never automatically treat multiple rows with the same ID as separate orders.

In this example, amounts are integers; total computation uses exact integers. The `average` field returns a `float` to illustrate the mean rate. If a financial application requires specific rounding rules, compute with integers per business rules or an appropriate decimal type rather than blindly accepting `float` precision.

### 8.1. A Search Function for the First Element Can Stop Early

If the system needs only the **first matching order**, with no other aggregations:

~~~python
def find_first_paid_at_least(
    orders: list[Order], threshold_vnd: int
) -> Order | None:
    if type(threshold_vnd) is not int or threshold_vnd < 0:
        raise ValueError("Threshold must be a non-negative integer")

    for order in orders:
        if order.status == "PAID" and order.amount_vnd >= threshold_vnd:
            return order
    return None


first = find_first_paid_at_least(orders, 500_000)
assert first is not None and first.order_id == "DH003"
~~~

In this lesson, the standalone search function assumes records already passed type and status checks at data ingestion. It shows how **`return` inside a loop** ends the function right after finding the first match.

## 9. Hand Simulation: How Does State Change?

By recording state after each pass, we can catch counting, filtering, and update bugs before deployment.

| After Processing | `paid_count` | `paid_total` (VND) | `first_high` | `high_ids` | `max_paid` |
| --- | ---: | ---: | --- | --- | --- |
| No orders yet | 0 | 0 | None | [] | None |
| DH001, PAID 250,000 | 1 | 250,000 | None | [] | DH001 |
| DH002, PENDING 950,000 | 1 | 250,000 | None | [] | DH001 |
| DH003, PAID 700,000 | 2 | 950,000 | DH003 | [DH003] | DH003 |
| DH004, PAID 500,000 | 3 | 1,450,000 | DH003 | [DH003, DH004] | DH003 |
| DH005, CANCELLED 300,000 | 3 | 1,450,000 | DH003 | [DH003, DH004] | DH003 |
| DH006, PAID 125,000 | 4 | 1,575,000 | DH003 | [DH003, DH004] | DH003 |

Three points to notice:

1. **DH002 has amount 950,000 yet is not selected**, because the predicate requires both `status == "PAID"` and `amount >= 500_000`.
2. After DH004, `first_high` is **not overwritten**; it stays DH003, the first qualifying element.
3. `high_ids` keeps order DH003 then DH004, matching traversal order.

Hand simulation is particularly effective against **off-by-one** bugs, wrong initialization, adding invalid elements, or wrong update order.

## 10. Proving Correctness with Loop Invariants

An algorithm can answer correctly on a few examples yet still fail on other data. To reason more rigorously, we establish **invariants** at each step.

Let \(n\) be the number of input orders and \(i\) be the number of orders processed so far. After each pass, consider the **prefix** consisting of the exact first `i` orders.

Desired invariants:

1. `paid_count` equals **the count of PAID orders in the prefix**.
2. `paid_total` equals **the sum of amounts of PAID orders in the prefix**.
3. `high_ids` equals **the list of IDs of all qualifying PAID orders in the prefix**, preserving occurrence order.
4. `first_high` is **the first qualifying PAID order in the prefix**, or `None` if none exists yet.
5. `max_paid` is **the PAID order with largest amount in the prefix**, favoring earliest occurrence on ties; or `None` if no PAID order seen yet.

### 10.1. Initialization

Before the first pass, \(i=0\), empty prefix:

- Number of PAID orders = 0.
- PAID total amount = 0.
- Filtered list is empty.
- No first or maximum element exists yet.

Thus initial values `0`, `[]`, and `None` satisfy all invariants.

### 10.2. Maintenance

Assume the invariants hold after `i` elements:

- **Non-PAID order:** skip all updates; the new prefix adds one order belonging to none of the counted sets, so all invariants remain true.
- **PAID order:** increment the counter and add the exact amount of the new order; thus prefix count and sum update accurately.
- If the PAID order **meets the threshold**, append its ID to the filtered list. Only if `first_high` is unset do we set it to the current order, preserving the "first" meaning.
- If the PAID order has an amount **strictly greater** than the previous maximum, update `max_paid`; if less than or equal, keep the existing result. Thus maximum stays accurate and preserves the tie-breaking rule favoring earliest occurrence.

Hence the invariants hold after \(i+1\) passes.

### 10.3. Termination and Conclusion

The `for` loop traverses a finite list, advancing to the next element on each iteration; after `n` passes no unprocessed elements remain. The invariants at \(i=n\) confirm the results hold for the **entire list**.

`average` is computed from `paid_total` and `paid_count` **after the loop finishes**, with a nonzero-denominator check. Thus the average result also obeys the specification.

This argument proves **algorithm correctness** under the preconditions (finite list, valid data, immutable during traversal). It does not prove source data reflects the real world accurately or that the system handled duplicate IDs properly if unmentioned by the specification.

## 11. Time and Space Complexity

Let \(n\) be the number of input elements, \(k\) be the number of qualifying PAID orders, and \(p\) be the 1-based position of the first matching element, if any.

| Problem | Worst-Case Time | Auxiliary Space | Can Stop Early? |
| --- | --- | --- | :---: |
| Existence check | O(n) | O(1) | Yes |
| Find first matching element | O(n) | O(1) | Yes |
| Count matching elements | O(n) | O(1) | No, if exact count needed |
| Sum | O(n) | O(1) | No |
| Find maximum | O(n) | O(1) | Usually no |
| Filter and store `k` results | O(n) | O(k) | No, if all needed |
| Single pass computing multiple results as in Sec. 8 | O(n) | O(k) | No, must finish aggregation |

These costs assume reading an element, checking status, comparing amounts, and updating counters/sums are constant-cost operations in the analysis model, while appending to a dynamic list uses typical **amortized cost**. If elements carry huge strings or checks require network calls, corresponding costs must enter the model.

### 11.1. Best and Worst Cases of Search

- If the first element matches, search stops after **1 check**: `O(1)` best case.
- If the matching element is last or absent, the algorithm inspects **`n` elements**: `O(n)` worst case.
- If the first matching element sits at position `p`, the number of inspected elements equals `p`.

**O(n)** describes how operation count grows as `n` increases, not absolute time in milliseconds. Nor does it mean all `O(n)` algorithms run at the same actual speed.

### 11.2. One Pass or Multiple Passes?

Computing sum and count in **two separate passes** takes around \(2n\) checks total, still **O(n)**. Combining into one pass can trim constant factors, yet may make code more complex.

Favor clarity; optimize pass count only when data is large enough or data-reading cost is significant. If only `first_high` is needed, do not default to a full aggregation function that forfeits early stopping.

### 11.3. When Is Binary Search Better Suited?

**Binary search** requires data organized in **an order matching the search key** plus efficient access to the middle position. The order list in the example is stored in processing order, not sorted by amount or status, so binary search cannot arbitrarily find "the first PAID order meeting the threshold."

If a list is **already sorted by an appropriate key** and many queries are needed, binary search can take just `O(log n)` comparisons per query. However, sorting initially costs `O(n log n)`, destroys business order, and may be uneconomical for a single lookup.

## 12. Edge Cases to Handle

| Situation | Appropriate Handling |
| --- | --- |
| Empty list | `count=0`, `total=0`, empty filtered list; `first`, `max`, `average` are `None` |
| No PAID orders | No first/max order; average undefined |
| All PAID orders below threshold | Filtered list empty, `first_high=None`, yet total and count still valid |
| Threshold equals 0 | Every PAID order with non-negative amount meets threshold |
| Negative or wrong-type threshold | Raise error before traversing |
| Order with amount 0 | Still valid PAID order per assumptions; can be maximum if sole PAID order |
| Two orders tied for largest amount | Return earliest occurrence if using `>`; rule must be stated |
| Duplicate order IDs | If business requires unique IDs, validate or constrain source; do not treat blindly as two valid orders |
| Cancelled order with high amount | Must not enter PAID total or set |
| Unrecognized status, negative amount | Reject data or handle per policy; never silently add to total |
| List mutated while traversing | Must fix data to a point-in-time snapshot for results to be meaningful |

### Distinguishing Counting Units

"Counting PAID rows" differs from "counting **unique PAID order IDs**." If the data source duplicates order IDs due to sync retries or `JOIN`s, the two numbers differ. Counting uniquely may require a `set` of seen IDs, increasing memory to `O(u)` for `u` distinct IDs, or handling uniqueness inside the database.

## 13. Designing Tests from Specifications

A few passing examples on sample data do not prove an algorithm always works. A test suite should include normal examples, empty data, boundary cases, and cases distinguishing interpretations.

### 13.1. Manual Test Table

| Test Case | Input | Expected |
| --- | --- | --- |
| Sample dataset | 6 orders, threshold 500,000 | Count 4, total 1,575,000, first DH003, high [DH003, DH004], max DH003 |
| No orders | Empty list | Count 0, total 0, first/max/average `None`, high [] |
| No PAID orders | Only PENDING, CANCELLED | Count 0, total 0, no maximum |
| One 0-VND PAID order | Threshold 0 | Count 1, total 0, first/max is that order |
| Two PAID orders tied at max | Both 700,000, defined order | Max is the earlier order |
| PENDING order larger than all PAID | PENDING 2,000,000, PAID 50,000 | Max considers only PAID 50,000 |
| Invalid threshold | -1 or 2.5 | Raise error |
| Invalid record | Empty ID, unknown status, negative amount | Raise data error |

### 13.2. Python Tests

The snippet below can be placed **after the complete program** for verification:

~~~python
assert summary.paid_count == 4
assert summary.paid_total_vnd == 1_575_000
assert summary.high_value_ids == ["DH003", "DH004"]
assert summary.first_high_value is not None
assert summary.first_high_value.order_id == "DH003"
assert summary.max_paid is not None
assert summary.max_paid.order_id == "DH003"
assert summary.average_paid_vnd == 393_750.0

empty = summarize_orders([], threshold_vnd=500_000)
assert empty.paid_count == 0
assert empty.paid_total_vnd == 0
assert empty.high_value_ids == []
assert empty.first_high_value is None
assert empty.max_paid is None
assert empty.average_paid_vnd is None

zero = summarize_orders(
    [Order("Z", "PAID", 0)],
    threshold_vnd=0,
)
assert zero.first_high_value is not None
assert zero.first_high_value.order_id == "Z"
assert zero.max_paid is not None
assert zero.max_paid.amount_vnd == 0
assert zero.average_paid_vnd == 0.0

tie = summarize_orders(
    [Order("A", "PAID", 700_000),
     Order("B", "PAID", 700_000)],
    threshold_vnd=500_000,
)
assert tie.max_paid is not None and tie.max_paid.order_id == "A"

try:
    summarize_orders(orders, threshold_vnd=-1)
except ValueError:
    pass
else:
    raise AssertionError("Must reject negative threshold")
~~~

The checks above are **code for learners to practice with**, not a claim they were executed in a project environment. Alongside example tests, one can add **property tests**:

- `0 <= paid_count <= len(orders)`.
- `len(high_value_ids) <= paid_count`.
- `first_high_value is None` if and only if `high_value_ids` is empty, on valid inputs.
- If `max_paid` exists, its amount is no smaller than any PAID order in the input.
- Appending a valid PENDING order to the end leaves PAID count, total, filtered list, and max unchanged.

These invariants and properties catch defects even when exact outputs are not precomputed.

## 14. From Loops to `map`, `filter`, `reduce`

Many systems express collection processing using three ideas:

1. **Map:** transform each element into another value.
2. **Filter:** keep elements satisfying a predicate.
3. **Reduce/Fold:** accumulate a result from multiple elements via an update rule.

For example, using the `orders` list created earlier:

~~~python
# Filter paid orders, then extract each order's amount.
paid_amounts = [
    order.amount_vnd
    for order in orders
    if order.status == "PAID"
]
assert paid_amounts == [250_000, 700_000, 500_000, 125_000]

# Sum can be computed via generator expression without building an intermediate list.
total_paid = sum(
    order.amount_vnd
    for order in orders
    if order.status == "PAID"
)
assert total_paid == 1_575_000

# any() can stop once the first qualifying element is found.
has_high_value = any(
    order.status == "PAID" and order.amount_vnd >= 500_000
    for order in orders
)
assert has_high_value is True
~~~

**Accumulation thinking is still present** in these functions even if the programmer does not write an explicit `for` loop. `sum` updates a running total; `any` accumulates existence and can stop early; list comprehensions perform traversal and filtering.

### 14.1. Identity Elements and Associativity

An accumulation operation usually has a natural **identity element**:

| Accumulation | Common Initial Value | Why? |
| --- | --- | --- |
| Arithmetic sum | 0 | \(0+x=x\) |
| Arithmetic product | 1 | \(1\times x=x\) |
| Counting | 0 | No elements seen yet |
| Check "at least one" | False | No evidence of existence yet |
| Check "all satisfy" | True | Empty prefix has no counterexample |
| List concatenation | [] | Empty list adds no elements |
| Min/max on potentially empty set | `None` or first valid element | Never assume 0 is an extremum |

In parallel processing, an **associative** reduction can be computed in chunks and combined. Integer addition is associative under exact arithmetic; string concatenation requires preserving **order** even though it is associative; subtraction is non-associative and cannot be arbitrarily regrouped.

With floating-point numbers, addition order can affect the result due to rounding, even though mathematical real addition is associative. This is why financial data and scientific computing must carefully select numeric types, processing order, and error tolerances.

## 15. When Data Comes from Files, Networks, or Databases

In the example, all orders already sat in a `list`. Real systems may read data from:

- **Files:** read line by line or record by record instead of loading everything into RAM.
- **Networks/APIs:** receive data paginated or streamed, subject to latency, failures, or duplicate deliveries.
- **Databases:** filter, search, count, and aggregate right inside the DBMS, leveraging indexes and query plans.

~~~mermaid
flowchart LR
    A["File / API / Database"] --> B["Read record by record"]
    B --> C["Validate data<br/>and PAID condition"]
    C --> D["Update count, total, max"]
    C --> E["Emit or store qualifying order list"]
    D --> F["Summary"]
    E --> G["Result list"]
~~~

### 15.1. Streaming Traversal

If data is **read sequentially** and each element needs processing only once, counters, sums, and maxima can update **online** (*streaming*) using fixed auxiliary space. Retaining all matching IDs still needs space proportional to kept elements, unless emitted downstream.

For **infinite streams**, there is no "end of the entire list." The problem must shift to aggregating over **time windows**, **record counts**, or defined data checkpoints.

### 15.2. SQL Query Example

Suppose there is an `orders` table with columns `order_id`, `status`, `amount_vnd`, and a `created_at` column if chronological order is needed:

~~~sql
-- Count and aggregate paid orders.
SELECT COUNT(*) AS paid_count,
       COALESCE(SUM(amount_vnd), 0) AS paid_total_vnd,
       MAX(amount_vnd) AS max_paid_amount
FROM orders
WHERE status = 'PAID';

-- Find one PAID order meeting threshold; order must have a rule.
SELECT order_id, amount_vnd
FROM orders
WHERE status = 'PAID' AND amount_vnd >= 500000
ORDER BY created_at ASC, order_id ASC
LIMIT 1;

-- List of qualifying PAID IDs in deterministic order.
SELECT order_id
FROM orders
WHERE status = 'PAID' AND amount_vnd >= 500000
ORDER BY created_at ASC, order_id ASC;
~~~

Points to note:

- A `SELECT` query **without `ORDER BY`** does not guarantee row order. If "first order" has business meaning, specify and query by a deterministically ordered key.
- `COUNT(*)` can return 0 on an empty set; `SUM` and `MAX` typically return `NULL` when no rows match, so the example uses `COALESCE` for the sum. Define empty-data rules clearly.
- Indexes can make filtering and queries efficient, yet one must never conclude SQL is always faster than a loop in every situation.
- These SQL statements illustrate common syntax with `LIMIT`; exact equivalent syntax, numeric types, and `NULL` rules must be verified for the specific DBMS.

### 15.3. Consistent Data and Preventing Double-Counting

If an API returns the same order across two pages, naive addition will **double-count**. If an order transitions from PENDING to PAID between page fetches, aggregation may mix data from different points in time.

A production workflow must clarify:

1. **Processing unit**: row, unique order, or state event?
2. **Data point in time**: does the entire list belong to a single snapshot, or is data mutating?
3. **Identifier**: are order IDs unique and stable?
4. **Deduplication**: deduplicate by ID, by event, or no deduplication?
5. **Idempotency**: will retrying a page or message add to the sum twice?

Operating systems provide processes, memory, and I/O; networks transmit data with latency and faults; databases can enforce partial consistency via transactions and constraints. A **correct traversal algorithm** still needs **properly defined inputs** to produce useful outputs.

## 16. Common Pitfalls in Traversal and Accumulation

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Initializing counter to 1 | Overcounts even on empty lists | Initialize to 0, check empty prefix |
| Forgetting to increment index in `while` | Can loop infinitely | Prove decreasing variable and termination condition |
| Using `index <= n` instead of `index < n` | Out-of-bounds access | Test empty lists and last element |
| Checking amount only, skipping PAID status | Miscounts PENDING/CANCELLED | Define predicate with all conditions |
| Overwriting `first` on every match | Returns last element instead of first | Assign only when result is unset |
| Using `>=` for max when wanting first element | Ties pick the later occurrence | Specify tie-breaking rule clearly |
| Dividing for average when count is 0 | Division by zero or misleading value | Check condition before dividing |
| Initializing max to 0 for all domains | Wrong on negative values or empty cases | Use `None` or first valid element |
| Stopping at first match when counting/aggregating | Misses later elements | Distinguish find-one from find-all |
| Assuming input is always time-ordered | "First" gets misinterpreted | Specify and enforce processing order |
| Counting duplicate rows as separate orders | Inflated counts and totals | Clarify identifiers and deduplication |
| Loading huge datasets just for a count | Wastes RAM and transfer time | Aggregate at source or stream |

## 17. Self-Practice Exercises

### Exercise 1 — Traversal and Simulation

For the six orders in Section 1, build a table of `paid_count` and `paid_total` after each pass without looking back at Section 9. Why are DH002 and DH005 excluded from the total despite nonzero amounts?

### Exercise 2 — Changing the Threshold

If the high-value PAID threshold changes from 500,000 to **200,000 VND**, state:

1. The first PAID order meeting the threshold.
2. The list of **all** order IDs meeting the threshold.
3. Do PAID count, total amount, and maximum change?

*Reference answer:* first DH001; list [DH001, DH003, DH004]; PAID count 4, total 1,575,000 VND, and max DH003 are unchanged because they do not depend on the filter threshold.

### Exercise 3 — Missing Data

Write a function taking a list of integers and returning **the largest number**, or `None` if the list is empty. Explain why returning 0 by default is wrong.

### Exercise 4 — Checking Correctness

Write a loop invariant for an algorithm counting even numbers in a list. Prove three steps: initialization, maintenance after each element, and conclusion after traversal finishes.

### Exercise 5 — Spotting a Search Bug

A programmer writes:

~~~python
def bad_first(numbers, target):
    found = None
    for value in numbers:
        if value == target:
            found = value
    return found
~~~

Does this return the **target value** when found? Does it identify the **first position** of `target`? Fix the function to return the **first occurrence index**, or `None` if absent, while stopping early.

### Exercise 6 — Comparing Two Algorithms

Approach A traverses once to count and sum. Approach B traverses twice: once to count and once to sum. What is the Big-O complexity of both? Under what circumstances does Approach A offer a clear practical advantage?

### Exercise 7 — Maximum and Ties

Given score list `[6, 9, 4, 9]`. Write an algorithm returning **the index of the first maximum element**, predict the output, and explain why `>` differs from `>=` in the update step.

### Exercise 8 — Paginated Data Traversal

An API returns 100 orders per page, yet does not guarantee cross-page consistency when new orders arrive. What else do you need to know to determine "the first PAID order by creation time" and compute a duplicate-free sum?

### Exercise 9 — Summing Without Holding All Data

Suppose reading a huge file where each line is an integer. Describe a single-pass algorithm to sum and count positive numbers. How much auxiliary space is needed if lines are not retained? What changes if all positive numbers must be returned?

### Exercise 10 — Choosing Data Structures

Why can searching in insertion order use a list, whereas repeated lookups by unique order ID benefit from a **hash table / dictionary**? Compare index-building cost against multi-query benefit, and state how duplicate order IDs are handled.

## 18. Single-Pass Design Checklist

1. **What data is traversed?** Fixed list, database rows, or event stream?
2. **What does "each element" mean?** Row, record, unique entity, or state event?
3. **Does traversal order matter?** If "first" is needed, how is order defined?
4. **Is the predicate complete?** Are multiple Boolean conditions needed simultaneously?
5. **What result type is required?** Boolean, one element, position, count, sum, maximum, or list?
6. **How are accumulators initialized?** Right for empty prefix and special data?
7. **When can it stop early?** Could that skip results required by the specification?
8. **What is the invariant?** After `i` elements, what exact quantity does each variable represent?
9. **How are empty lists and no-match cases handled?**
10. **Are O(n) and O(k) costs suitable for data scale?** Are indexes, streaming, or source-side aggregation needed?
11. **Is data consistent, valid, and duplicate-free per business rules?** Are network, I/O, DB, or retry risks considered?
12. **Do tests cover normal, boundary, tie, invalid, and missing-data cases?**

## Takeaways

- **Sequential traversal** inspects elements in order; **linear search** uses a condition to find elements; **accumulation** uses state variables to update a summary of processed items.
- **Finding the first element** and **existence checks** usually allow early stopping. **Exact counting, summing, filtering all, and finding maxima** generally require inspecting the whole input.
- Proper initialization matters: **counts/sums start at 0**, filtered lists start empty; **min/max on possibly empty data** should explicitly represent "none yet."
- **Loop invariants** describe the exact meaning of variables after processing each prefix, helping prove correctness and spot bugs.
- One pass over `n` elements usually takes **O(n)** time. Auxiliary space is **O(1)** for summary variables, yet **O(k)** if retaining `k` matching items.
- Results from a correct algorithm still depend on input data, ordering, uniqueness, and consistency. In real systems, algorithmic knowledge must connect with data structures, operating systems, networks, and databases.

**Self-check question:** If an API returns millions of order records and you only need to know **whether any PAID order is ≥ 500,000 VND** and **the total PAID amount**, at what point can you stop reading data for each, and why do the two questions have different traversal requirements?
