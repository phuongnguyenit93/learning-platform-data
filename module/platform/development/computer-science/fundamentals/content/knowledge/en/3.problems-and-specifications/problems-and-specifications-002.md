# Defining Input Domains, Output Domains, and Validity Conditions

A requirement like "find the position of a lookup number in a list" seems clear enough to program. But what if the list is empty, unsorted, or contains duplicate elements? When not found, what number does the function return? If the caller passes a string instead of an integer, should the program keep computing or report an error?

Before designing an algorithm, we need to define the **input domain**, **output domain**, and **validity conditions**. These three components turn a vague requirement into a **specification** verifiable by reasoning and testing.

This lesson is part of the **Problems and Specifications** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Clearly defining a problem contract is the foundation of computational thinking, logic, information representation, algorithm selection, data structures, and complexity analysis. It is also essential in APIs and in programs running on operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish between **acceptable values**, **valid inputs**, **permitted outputs**, and **correct outputs**.
- Describe data domains using types, lengths, value ranges, inter-field relationships, and system constraints.
- Write clear **preconditions** and **postconditions**.
- Define behavior for invalid inputs, not-found cases, and operational failures.
- Turn validity conditions into test cases, especially at boundaries.
- Recognize how the input domain impacts algorithmic correctness and cost.

## 2. Three Components of a Specification

The **input domain** answers "what objects can the program receive?" For example, a list of integers, a graph, a Unicode string, or a JSON record.

**Validity conditions** answer "among the receivable values, which ones are permitted for the problem to make sense?" Any list of integers can be passed to a binary search function, but that algorithm requires a **sorted** list; an arbitrary list does not satisfy the precondition.

The **output domain** answers "what forms of results can the program return?" To know whether a result is *correct*, we also need a **rule relating output to input**: returning an integer index can still be wrong if that index does not point to the target element.

### 2.1. Modeling with Sets and Logic

Let:

- $D$ be the set of values representable at the interface under consideration.
- $P(x)$ be the proposition "$x$ satisfies all validity conditions".
- $I=\{x\in D\mid P(x)\}$ be the **valid input domain**.
- $O$ be the set of permitted successful results.
- $f:I\to O$ be the rule for computing results on valid inputs.

For example, in a problem computing average grades on a 0–10 scale, we can specify the input as a **non-empty list** of finite numbers in the interval $[0,10]$, and the output as the arithmetic mean. Returning any number in $[0,10]$ is not enough: the result must equal the sum of the scores divided by the number of scores.

Note that some requests cannot even be decoded, such as bytes that cannot be parsed as JSON. Those requests are rejected **before value validation**. The interface contract must define behavior for both unparseable data and parsed-but-invalid data.

| Concept | Check question | Search example |
|---|---|---|
| Input shape | What fields and types exist? | A sequence of integers and an integer target |
| Validity | What conditions must hold? | Sequence sorted in non-decreasing order |
| Output domain | Which return values are permitted? | Index from $0$ to $n-1$ or $-1$ |
| Postcondition | What makes the result correct? | Index of the first occurrence |
| Invalid input | What is the response? | Type or ordering exception |

### 2.2. Common Classes of Conditions

| Category | Example condition |
|---|---|
| **Type** | `age` is an integer, `name` is a string |
| **Shape** | Object has all required fields; array is strictly two-dimensional |
| **Value range** | $1\le quantity\le1000$ |
| **Ordering** | Non-decreasing sequence; `start_time` precedes `end_time` |
| **Uniqueness** | Product SKU does not repeat in the list |
| **Relationship** | `min_value` is no greater than `max_value` |
| **Business rule** | Cannot book a seat for a closed session |
| **Environment** | File exists, write permission is granted, warehouse has stock |
| **Resource** | At most 10,000 elements per request |

A valid input must satisfy all applicable conditions **simultaneously**. A value with the right type but out of range is still invalid; a properly formatted pair of timestamps can still be invalid if the end time precedes the start time.

### 2.3. Distinguishing Easily Confused Values

- A **missing field** differs from a field whose value is **`null`**.
- An empty string `""` differs from an empty array `[]`; either may be allowed or forbidden depending on the requirement.
- The number `0` is not the same as missing data; "0 items" may be rejected in an order yet valid when querying inventory count.
- The string `"42"` differs from the integer `42` if the interface performs strict type checking.
- 0-based indexing differs from 1-based indexing.
- The condition $0\le x<10$ differs from $0<x\le10$ right at the two boundary points.

## 3. Running Example: Finding the First Position of a Number

Problem:

> Given a sequence of integers sorted in **non-decreasing** order and an integer $x$. Return the **first** occurrence index of $x$ using 0-based indexing. If not found, return $-1$.

### 3.1. Input Domain Specification

The input is a pair $(a,x)$, where:

- $a=[a_0,a_1,\ldots,a_{n-1}]$ is a finite sequence of integers, $n\ge0$.
- $x$ is an integer.
- For all $i$ from $0$ to $n-2$, $a_i\le a_{i+1}$.
- Empty sequences are accepted; negative numbers and duplicate elements are accepted.

This can be denoted as:

\[
I=\{(a,x)\mid a\in\mathbb{Z}^{*},\ x\in\mathbb{Z},\
\forall\,0\le i<|a|-1:\ a_i\le a_{i+1}\}.
\]

Here $\mathbb{Z}^{*}$ denotes finite sequences of integers, **including the empty sequence**. When $n<2$, the ordering condition is automatically satisfied because there is no pair of adjacent elements to compare.

### 3.2. Output Domain Specification

With $n=|a|$, the set of return values is:

\[
O_n=\{-1\}\cup\{0,1,\ldots,n-1\}.
\]

The **postcondition** specifies:

1. Result $y=-1$ **if and only if** there exists no $i$ with $a_i=x$.
2. If $y\ge0$, then $a_y=x$ and for all $j<y$, $a_j\ne x$.

The second condition forces $y$ to be the **first occurrence**. Given `a=[1,1,3,7]`, `x=1`, the answer must be `0` even though `1` is also an index containing an element equal to `x`.

### 3.3. Function Contract

```text
FUNCTION: first_index(a, x)

PRECONDITIONS:
  a is a finite sequence of integers, sorted in non-decreasing order
  x is an integer

POSTCONDITIONS:
  x not in a  -> return -1
  x in a      -> return smallest index i where a[i] == x

INVALID INPUT:
  wrong type  -> TypeError
  unsorted    -> ValueError

SIDE EFFECTS:
  does not modify a
```

**Preconditions** specify what inputs must satisfy before applying the algorithm. **Postconditions** are the guarantee on the result when preconditions are met. If a method accepts unvalidated input, how errors are reported must be defined at the interface boundary.

### 3.4. Python Implementation

```python
def tim_vi_tri_dau_tien(a: list[int], x: int) -> int:
    if not isinstance(a, list):
        raise TypeError("a must be a list")
    if type(x) is not int or any(type(v) is not int for v in a):
        raise TypeError("x and every element in a must be an integer")
    if any(a[i] > a[i + 1] for i in range(len(a) - 1)):
        raise ValueError("a must be sorted in non-decreasing order")

    trai, phai = 0, len(a)
    while trai < phai:
        giua = (trai + phai) // 2
        if a[giua] < x:
            trai = giua + 1
        else:
            phai = giua

    if trai < len(a) and a[trai] == x:
        return trai
    return -1


print(tim_vi_tri_dau_tien([1, 1, 3, 7], 1))  # 0
print(tim_vi_tri_dau_tien([1, 1, 3, 7], 2))  # -1
print(tim_vi_tri_dau_tien([], 5))            # -1
```

The function uses binary search to find the **lower bound**, i.e., the first position with a value not less than $x$. It then checks whether that position actually contains $x$. If so, that is the first occurrence; otherwise, the result is $-1$.

Checking `type(v) is int` reflects the strict type policy of this example: in Python, `bool` is a subclass of `int`, yet `True` and `False` are not accepted as input integers here.

**Cost analysis:** The binary search part takes $O(\log(n+1))$ time and $O(1)$ auxiliary memory. The two steps validating types and ordering scan the sequence and cost $O(n)$, so **this entire function** takes $O(n)$ time. When the caller guarantees the preconditions beforehand, a core function omitting validation can achieve $O(\log(n+1))$. Always state the scope of cost accounting and do not confuse the core algorithm's complexity with the entire interface's complexity.

Do not automatically sort an out-of-order sequence to "fix the input": sorting can alter the original indices that the problem asks for.

### 3.5. Verifying with a Case Table

| Input | Valid? | Result | Reason |
|---|---|---|---|
| `[1,1,3,7]`, `x=1` | Yes | `0` | Takes first occurrence |
| `[1,1,3,7]`, `x=2` | Yes | `-1` | Not found |
| `[]`, `x=0` | Yes | `-1` | Empty sequence is allowed |
| `[-5,-1,0]`, `x=-1` | Yes | `1` | Negative numbers are allowed |
| `[3,1,2]`, `x=1` | No | `ValueError` | Sequence out of order |
| `[1,2]`, `x="2"` | No | `TypeError` | Target has wrong type |
| `[True,2]`, `x=2` | No | `TypeError` | Rejects Boolean |

This table serves both as specification documentation and as a basis for building test cases.

## 4. Business Example: Specifying an Order Pricing API

When designing an order pricing feature, the contract needs not only data types but also business rules, rounding behavior, and invalid-data handling.

### 4.1. Structure and Validity Domain

Suppose the API receives JSON:

```json
{
  "items": [
    {"sku": "BOOK-01", "quantity": 2, "unit_price_vnd": 60},
    {"sku": "PEN-02", "quantity": 1, "unit_price_vnd": 85}
  ],
  "discount_percent": 10
}
```

Choose the following **illustrative** conditions:

| Field | Type | Condition |
|---|---|---|
| `items` | Array of objects | From 1 to 100 line items |
| `sku` | String | Non-empty; line items must not have duplicate SKUs |
| `quantity` | Integer | $1\le quantity\le1000$ |
| `unit_price_vnd` | Integer | $0\le unit\_price\_vnd\le 10^9$ |
| `discount_percent` | Integer | $0\le discount\_percent\le100$ |

All fields above **must be present** and must not be `null`. Do not automatically coerce numeric strings into integers. A real-world contract should also specify length and character set for SKUs, whitespace handling, and a policy for unrecognized fields.

This example assumes unit prices are supplied from a trusted source. In a real retail system, the server usually must fetch **authoritative unit prices** from the data store rather than trusting prices sent by a browser.

### 4.2. Result Formulas and Rounding

Let:

\[
S=\sum_{i=1}^{m} quantity_i\times unit\_price\_vnd_i,
\]

\[
D=\left\lfloor \frac{S\times discount\_percent}{100}\right\rfloor,
\qquad T=S-D.
\]

$S$ is the subtotal before discount, $D$ is the discount **rounded down to whole VND**, and $T$ is the payable total. The output must be an object containing three non-negative integers:

```json
{
  "subtotal_vnd": 205,
  "discount_vnd": 20,
  "total_vnd": 185
}
```

In the example above, $S=2\times60+85=205$ VND, $D=\lfloor20.5\rfloor=20$ VND, and $T=185$ VND.

**The rounding rule is part of the specification.** If $S=105$ VND and the discount rate is $10\%$, rounding the *discount amount* yields $D=10$, $T=95$. Computing $\lfloor S\times0.9\rfloor$ directly yields $94$ instead. Failing to state the order of rounding allows two implementations to return different answers.

In the example, there are at most 100 line items, each with at most 1,000 units, and unit price at most $10^9$ VND. The maximum subtotal is $10^{14}$ VND. Implementers must choose a numeric type with sufficient capacity and guard against overflow in the language, database, or protocol used. For currency, integers in the chosen smallest currency unit are generally more suitable than binary floating-point numbers to avoid representation discrepancies.

### 4.3. Error Domain and Special Cases

Suppose the input has `quantity=0`. The API might use an error structure like:

```json
{
  "error": {
    "code": "INVALID_QUANTITY",
    "field": "items[0].quantity",
    "message": "quantity must be an integer from 1 to 1000"
  }
}
```

This is an **example convention**, not a mandatory format for every API. In HTTP, a system might choose status 400 or 422 for invalid requests depending on its design; error-code mappings must be stated clearly so callers handle them consistently.

Several cases require explicit decisions:

- `items=[]`: reject because at least one line item is required.
- `discount_percent=0`: valid, no discount.
- `discount_percent=100`: valid, payable total equals 0.
- Two lines with duplicate `sku`: under the illustrative contract, **reject** rather than silently merging.
- Discontinued SKU or changed price: must specify how the price table and business state are read.
- "Calculating price" differs from "confirming payment": a payment operation requires rules for transactions, balances, failures, and state changes, beyond arithmetic formulas.

## 5. Distinguishing Invalid Input from System Failures

Not every failure means the input was wrong.

| Category | Example | What the response should describe |
|---|---|---|
| Syntax or encoding error | JSON missing a bracket; bytes cannot be decoded | Unable to parse request |
| Type / structural error | Missing `items`; `quantity="5"` | Input validation rejection |
| Range violation | `quantity=-2`; `discount_percent=101` | Field-specific error code |
| Relationship violation | `start_time > end_time` | Reject combination of values |
| Business conflict | Seat was just booked by someone else | Conflict / current-state response |
| Operational failure | Database disconnected, disk full | Report incident, retry policy if appropriate |

In some problems, a user may send a **completely well-formed** request, yet the operation cannot succeed because state changed—for instance, booking a seat when it was free and committing when someone else has taken it. Distinguish **request data validity** from **executability at processing time**.

### 5.1. Time-Dependent Conditions and Atomicity

Suppose a system checks inventory count:

```text
Check remaining quantity >= requested quantity
                  ↓
        Create order and deduct inventory
```

If two requests run concurrently, both may observe sufficient stock before either deducts inventory. Therefore, a prior one-time check **does not guarantee** correctness during a later update. The specification must state invariants such as "inventory is non-negative", while the execution mechanism must ensure the condition is checked together with the update in an appropriate transaction or atomic operation.

In operating systems, checking "file exists and is writable" also cannot guarantee a subsequent write succeeds: permissions and file state can change. Operations need a defined operational-error return path.

## 6. Designing a Complete Output Domain

The output domain should clearly state **structure** and **meaning**:

| Result form | Example | What must be specified |
|---|---|---|
| Single number | `42` | Unit, sign, bounds, precision |
| Array | `[2,4,8]` | Whether sorted; whether duplicates or empty allowed |
| Object | `{"total":185}` | Required fields and field types |
| Optional value | `null` or object | When there is no result |
| Two-branch result | Success or error | Structure of each branch and error codes |
| Solution set | One or multiple options | Any single solution or all solutions |

In search problems, `-1` is a **sentinel value** meaning "not found" and **does not mean invalid input**. An optional type or `null` may be used instead of `-1`, but must be stated explicitly. A sentinel is only safe when it cannot collide with any valid result; for 0-based array indices, `-1` satisfies that condition.

In optimization problems, state clearly whether the output is the **optimal value**, **one optimal solution**, or **all optimal solutions**. Two paths with the same total cost can both be right if there is no requirement to pick one by a fixed tie-breaking order.

### 6.1. Deterministic or State-Dependent Results?

A pure computation function can be described by $f:I\to O$. For operations that read or write state, the result also depends on external data: system clock, files, database, network packets, or configuration.

We can model the operation as:

\[
(x,s_{\mathrm{before}})\longrightarrow(y,s_{\mathrm{after}}),
\]

where $x$ is the request, $s$ is the system state, and $y$ is the response. The specification must state which parts of state change, what must remain unchanged, and behavior if the operation fails.

For example, "check balance" and "transfer money" both work with monetary amounts, but transferring money must also guarantee the transaction does not lose money between accounts and specify how repeated requests are handled.

## 7. Validation at Trust Boundaries

In a service with a UI, API, business layer, and database, validity conditions may be checked in multiple places for different goals. Validation responsibilities must be clearly assigned.

```text
External data
       ↓
Decode / parse syntax
       │ error → unparseable request
       ↓
Check structure + types + value ranges
       │ error → invalid input
       ↓
Check relationships and business rules
       │ error → rule violation / conflict
       ↓
Algorithm / transaction / system
       │ error → operational failure
       ↓
Output satisfying postconditions
```

UI validation gives users fast feedback, but does not replace server-side validation when data arrives from external sources. Callers can bypass the UI or alter request payloads.

Differences in **representation** also affect the validity domain:

- The string `"5"` and JSON integer `5` have different types; if coercion is permitted, coercion rules and errors must be documented.
- `null` and an omitted field can carry different meanings.
- Floating-point `NaN` and infinity must not be accepted as ordinary numbers when calculations require finite values. Standard JSON has no literals for these values.
- Visually identical Unicode text can have different byte representations; identifier comparison requires a normalization and case-sensitivity policy.
- Timestamps must specify time zone, precision, and comparison rules when multiple systems participate.

### 7.1. Expressing Conditions in Code

Example function checking a sequence of finite scores from 0 to 10:

```python
import math


def kiem_tra_diem(diem: list[float]) -> None:
    if not isinstance(diem, list) or not diem:
        raise ValueError("Score list must not be empty")

    if any(
        type(x) not in (int, float)
        or not math.isfinite(x)
        or not (0 <= x <= 10)
        for x in diem
    ):
        raise ValueError("Each score must be a finite number from 0 to 10")
```

Checking `math.isfinite` rejects `NaN` and infinity, while the chained comparison defines an interval **inclusive of both 0 and 10**. This is only an illustrative policy: real systems may add element-count limits, rounding rules, and missing-value handling.

A clear specification lets assumptions be translated into code conditions and tests instead of remaining only in the author's head.

## 8. Turning Validity Domains into a Test Suite

A good specification enables building tests **before source code exists**. Two fundamental techniques are:

- **Equivalence partitioning**: divide inputs into groups sharing common properties and pick representatives.
- **Boundary value analysis**: test just below, right at, and just above bounds. Many "off-by-one" bugs appear here.

### 8.1. Item Quantity Testing Example

For the condition $1\le quantity\le1000$, select these cases:

| Value | Expected | Testing role |
|---|---|---|
| `0` | Invalid | Just below lower bound |
| `1` | Valid | At lower bound |
| `2` | Valid | Just above lower bound |
| `500` | Valid | Typical value |
| `999` | Valid | Just below upper bound |
| `1000` | Valid | At upper bound |
| `1001` | Invalid | Just above upper bound |
| `"1"` | Invalid | Wrong type under strict contract |
| `null` | Invalid | No integer value provided |
| Missing field | Invalid | Incomplete structure |

Do not test fields only in isolation. A record can satisfy every single-field condition yet still violate a **relationship** between fields. For example, two timestamps are each formatted properly, yet `start_time > end_time`.

### 8.2. Postconditions Must Also Be Tested

For the first-index search function in Section 3, instead of testing only a few pairs, we can check these properties across all valid sequences:

1. If `-1` is returned, no element equals `x`.
2. If index `y ≥ 0` is returned, `a[y] == x`.
3. If `y ≥ 0` is returned, no element `a[j] == x` exists with `j < y`.
4. The sequence `a` is not modified.

For the pricing function, properties to verify include:

\[
0\le discount\_vnd\le subtotal\_vnd,
\qquad
total\_vnd+discount\_vnd=subtotal\_vnd.
\]

These properties are **not sufficient** to prove the discount formula is right; a program that always returns zero discount would still satisfy them. Therefore, combine property-based tests with hand-calculated examples and boundary cases like a 105 VND subtotal with a 10% discount.

### 8.3. A Balanced Test Suite

A minimal test suite should cover:

- **Typical:** valid data with easily hand-verified results.
- **Valid boundaries:** lower bound, upper bound, empty set if permitted, single element, duplicate values.
- **Single-condition failures:** wrong type, missing field, out of range, out of order, duplicate IDs.
- **Multi-condition failures:** define which error the system reports first, or whether it aggregates errors.
- **Large scale:** element limits, processing time, memory, numeric overflow.
- **State changes:** a condition true at check time that is no longer true at execution time.

## 9. Input Domains Directly Affect Algorithm Selection

An algorithm can be very fast on one data domain yet incorrect on another.

| Input characteristic | Suitable direction and notes |
|---|---|
| Unsorted sequence | Linear search $O(n)$ for a single lookup |
| Non-decreasing sorted sequence | Binary search $O(\log(n+1))$ in the core |
| Repeated lookups by key | Consider a hash table or index; include construction cost |
| Very small element count | A simple solution is often easier to verify and maintain |
| Data too large for RAM | Needs streaming, chunked processing, or external storage |
| Concurrently changing data | Must define data snapshots and required consistency level |

Binary search's correctness depends on a sorted sequence. If the **entire sequence must be re-validated** on every lookup, the $O(n)$ validation cost can dominate the $O(\log n)$ search. Complexity reports must therefore state which costs are included and which layer is responsible for upholding preconditions.

Choosing **data representation** also stems from the value domain: bounded non-negative monetary amounts need sufficiently wide integer types; timestamps need time zones; identifier strings need matching rules; very large value spaces may require arbitrary-precision integers. Sharing the same business domain name does not guarantee the same representation fits.

## 10. Process for Drafting a Specification from a Natural Language Requirement

You can proceed step by step as follows:

1. **Identify the goal:** What needs to be found, computed, verified, or changed?
2. **List inputs:** Including environment state if the output depends on it.
3. **Choose types and units:** Integer/float, string, array, graph, VND, seconds, UTC, 0-based or 1-based indexing.
4. **Write validity conditions:** Shape, value ranges, ordering, uniqueness, inter-field relationships, resource limits.
5. **Describe outputs:** Shape, meaning, ordering, empty case, and multiple-answer case.
6. **State preconditions and postconditions:** What must hold before running, and what must a correct result satisfy?
7. **Specify errors:** Syntax, data, business, operational; are side effects allowed on error?
8. **Write examples and boundary cases:** At least one valid case, one invalid case, and boundary-adjacent cases.
9. **Evaluate resources and consistency:** Does the data scope fit the algorithm, numeric types, and execution environment?

### 10.1. Reusable Specification Template

```text
PROBLEM NAME / GOAL:

INPUTS:
  - Each field, type, unit, default value if any

VALIDITY CONDITIONS:
  - Value ranges, lengths, ordering, relationships, state

SUCCESS OUTPUT:
  - Type, structure, ordering, unit, precision, rounding

CORRECTNESS RULES:
  - Relationship between input and output; postconditions

SPECIAL CASES:
  - Empty, not found, multiple solutions, duplicate data

INVALID INPUT / OPERATIONAL ERRORS:
  - Detection method, error codes, error payload, side effects

LIMITS:
  - Size, time, memory, numeric types, concurrency

EXAMPLES AND TESTS:
  - Normal, valid boundary, invalid boundary, conflict
```

## 11. Common Mistakes

**Listing types without meanings.** "Two integers" is insufficient if one is length in meters and the other is temperature in degrees Celsius. Units and inter-field relationships must be described.

**Confusing not-found with invalid input.** A valid sequence lacking the target is a normal computation case; an unsorted sequence violates the chosen algorithm's precondition.

**Using vague words.** "Reasonable length", "approximate result", or "fast processing" do not yield tests on their own. Replace them with measurable limits, tolerances, or performance goals.

**Forgetting equality at boundaries.** "Greater than 18" differs from "18 and above"; `<` and `≤` produce different validity domains.

**Silent type coercion.** Converting `"001"` to `1` can lose identifier information; converting `1.9` to `1` corrupts quantities. Coercion should occur only when the contract allows it.

**Leaving rounding and units undefined.** A price calculation can be mathematically accurate yet wrong in business terms if rounded at a different step. Likewise, milliseconds differ from seconds, and local time differs from UTC.

**Checking state once and assuming it stays fixed.** Files, permissions, balances, and inventory counts can change between check and use.

**Evaluating speed while ignoring assumptions.** The $O(\log n)$ bound of binary search does not automatically hold if data is unsorted or the entire sequence is re-validated on every call.

## 12. Practice Exercises and Guided Solutions

### Exercise 1 — Filtering Passing Scores

A function receives a sequence of scores and a threshold $t$, returning a list of indices of scores $\ge t$ in **order of appearance**. The grading scale is 0–10.

**Task:** Propose an input domain, output domain, and result when the sequence is empty.

**Guided solution:** You can choose a finite list of length $n\ge0$; each score is a finite number in $[0,10]$ and $t\in[0,10]$. The output is a list of indices in $0\dots n-1$ in ascending order; when no score meets the threshold or the list is empty, return `[]`. Specify clearly whether decimal scores and `null` are accepted.

### Exercise 2 — Fixing a Vague Requirement

A requirement states: "Enter the number of car rental days, compute total price. Number of days must be reasonable; discounts may apply."

**Task:** Point out at least six details that must be added.

**Guided solution:** Type of day count; minimum and maximum bounds; whether 0 days is allowed; unit price and currency; definition of discount eligibility; calculation formula; rounding order; maximum amount; output shape; behavior on invalid input.

### Exercise 3 — Booking a Classroom

A scheduling API receives `room_id`, `start_time`, and `end_time`. State conditions that checking each field's type individually **cannot guarantee**.

**Guided solution:** End time must follow start time; time zones and representations must be consistent; the room must exist and be bookable; the schedule must not overlap confirmed bookings. Availability must be enforced during transaction commit so two requests cannot book the same room simultaneously.

### Exercise 4 — Valid Type but Wrong Result

A search function returns `3` when searching for `x=2` in `[1,2,2,2,5]`.

**Task:** Is the result in the output domain? Does it satisfy the postcondition of the problem in Section 3?

**Guided solution:** `3` is a valid index and `a[3]=2`, but it is not the first occurrence. The correct result is `1`. This shows that checking output type and range is insufficient to verify correctness.

### Exercise 5 — Checking a Discount Formula

An order subtotal is 105 VND, 10% off. One system returns `total_vnd=94`, another returns `95`.

**Task:** Which part of the specification is missing? Under the rule in Section 4, which result is right?

**Guided solution:** It must specify whether to *round the discount* or *round the post-discount total*. Under Section 4, $D=\lfloor105\times10/100\rfloor=10$ VND, so $T=105-10=95$ VND.

## 13. Pre-Implementation Specification Self-Check

Ask yourself:

- Can someone else construct a **valid input** without having to ask again about types, ranges, or field relationships?
- Are **invalid inputs** clearly defined, including missing data, empty inputs, and near-boundary values?
- For valid inputs, can a **correct result** be distinguished from a result that merely has the right type?
- Are not-found cases, multiple equally optimal results, and errors specified clearly?
- Have units, time zones, rounding rules, indexing conventions, and resource limits been defined?
- When system data changes or operations fail, does the interface have described behavior?

A good specification clearly defines **what is allowed** and **what must happen** before deciding **how to compute it**. As a result, algorithm design, correctness proofs, complexity analysis, and testing all rely on one consistent contract. This is also how programs coordinate across operating systems, networks, and databases without relying on hidden assumptions.
