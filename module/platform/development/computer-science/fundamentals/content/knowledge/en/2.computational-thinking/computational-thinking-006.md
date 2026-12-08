# Separating Input Data, Processing Rules, and Output Results

A computer program is often summarized in a short sentence: **receive data, process data, and produce results**. Yet when beginning to solve a real problem, learners easily mix these three parts together: reading data while computing, embedding business rules right inside the UI, or printing a message before precisely defining what makes that result correct.

In **computational thinking**, separating **Input**, **Process**, and **Output** turns a natural-language requirement into a problem that can be modeled, programmed, tested, and changed under control. It is also a bridge connecting problem-solving thinking to data representation, logic, algorithms, data structures, and how a program interacts with operating systems, networks, and databases.

## Learning Objectives

After this lesson, you can:

1. Identify inputs, processing rules, and outputs of a situation, even when the prompt has not described them clearly.
2. Distinguish **input data**, **data constraints**, **business rules**, and **output presentation**.
3. Create a clear processing contract: data types, assumptions, error cases, and the meaning of each output.
4. Implement examples as Python functions, separating data I/O from result computation.
5. Recognize hidden inputs such as time, database state, or configuration, and test boundary cases.

## 1. The Input – Process – Output (IPO) Framework

The **IPO** model describes a unit of processing at a conceptual level:

```mermaid
flowchart LR
    A["INPUT\nData and initial conditions"] --> B["PROCESS\nRules and processing steps"]
    B --> C["OUTPUT\nResult according to contract"]
    D["Constraints and assumptions"] -. "govern" .-> A
    D -. "govern" .-> B
```

We can write compactly:

```text
Result = Process(Input)
O = P(I)
```

This notation is helpful when **the input already contains all necessary information** and the processing is deterministic. If the result also depends on system state, time, configuration, or data stored elsewhere, those factors must also be included in the problem's input scope rather than silently ignored.

| Component | Question to Answer | Example in a Learning App |
| --- | --- | --- |
| **Input** | Which values does the program need to know? | Coursework score, final exam score |
| **Process** | Which conditions, calculations, and decision steps are applied? | Weighted score calculation, pass threshold check |
| **Output** | What shape and meaning must the result have? | Final score, pass/fail status, reason |
| **Constraints** | Which values are valid and within what scope do rules apply? | Integer scores from 0 to 100; weights already defined |

Another example: a route-finding app takes an origin, a destination, and a road network (**input**); runs a pathfinding algorithm for a specific criterion (**process**); and returns a route or a not-found notice (**output**). If the criterion changes from “fewest hops” to “shortest time,” the data model and algorithm may also have to change.

**Terminology note:** Input/Output in this lesson refers to **the role of data in a computation**. In operating systems, *I/O* also refers to input/output operations with files, devices, and networks. Reading a file is an I/O operation; the content read can then become the input to an algorithm. The two usages are related but not identical.

## 2. Identifying Inputs: Complete Information, Clear Meaning

Inputs are not just “fields typed by a user.” They can come from:

- **Users:** product quantities, scores, search addresses.
- **Files or databases:** student lists, inventory stock, relationships between objects.
- **External services:** exchange rates, shipping status, API responses.
- **Execution context:** current timestamp, time zone, configuration, caller permissions.
- **Prior state:** current shopping cart, remaining seats, login session.

Each data field should have a **name, type, unit, value range, and meaning**. For instance, a “score” as an integer from 0 to 100 differs from a 10-point scale; “price” could be pre-tax or post-tax; “date” must specify a time zone when deadlines are affected.

### 2.1. Raw input vs. normalized input

Distinguish two layers:

| Raw Data at System Boundary | Normalized Data for Processing |
| --- | --- |
| String `"75"` from a form | Integer `75` |
| String `"  abc123  "` | Code `"abc123"` if rules allow trimming whitespace |
| Date `"29/11/2026"` | Date value parsed according to the specified format |
| Amount `"100000"` | Numeric value paired with a defined currency unit |

The **parsing and normalization** step converts external representations into a uniform internal form understood by the algorithm. The subsequent **validation** step ensures values comply with the contract. Do not arbitrarily coerce every bad input into a valid value: for example, silently clamping a score of `105` to `100` hides a data-entry error unless the specification explicitly permits doing so.

### 2.2. Missing, mistyped, and out-of-range inputs

Three cases may require different responses:

1. **Missing data:** `diem_cuoi_ky` was not supplied.
2. **Wrong type/format:** `"ten"` was sent instead of a number.
3. **Out of valid range:** `120` was sent on a 0–100 scale.

Separating them makes error messages clear, prevents algorithms from receiving unsuitable data, and allows testing each condition individually.

## 3. Identifying Processing Rules: From Natural Language to Exact Steps

**Process** is the part that turns inputs into results. It may consist of arithmetic operations, boolean conditions, loops, searching, sorting, state updates, or coordinating multiple steps.

An effective way to analyze is to separate:

1. **Input validation rules:** data must have the right format and lie within allowed bounds.
2. **Business rules:** the system decides what counts, what is permitted, or what qualifies as passing.
3. **Algorithm:** the concrete sequence of operations to apply the rules efficiently.
4. **Error-handling rules:** how the system responds when input is invalid or an external dependency fails.

For example, the rule “orders get free shipping if merchandise subtotal reaches at least 500,000 VND” is a **business rule**. An algorithm implementing that rule might sum line-item amounts and compare against the threshold. Checking that each line-item quantity is a non-negative integer belongs to **input validation**. Deciding whether to display text in green or red belongs to **output presentation**.

### Rules must have sharp boundaries

Statements like “large orders get a discount” or “good students pass” are not ready to program because “large,” “good,” and exception cases are undefined. Rewrite them as explicit comparisons and decision branches; for example:

```text
If merchandise subtotal >= 500_000 VND:
    shipping fee = 0 VND
Else:
    shipping fee = 25_000 VND
```

This rule still needs clarification: is the subtotal computed before or after discounts; are there regional exceptions; what happens if the order is canceled? **Assumptions are part of the specification**, not arbitrary guesses made while coding.

## 4. Defining Outputs: The Problem's Contract

Output does not have to be a single number. It can be:

- A single value such as total amount, distance, or count.
- A structure with multiple fields like `{diem_tong_ket, dat, ly_do}`.
- A list of results, such as matching routes or eligible students.
- A decision accompanied by a reason, such as allowing/denying enrollment.
- A well-defined error response for invalid input.

When specifying outputs, answer: **which fields are required, what are the units, which values can appear, and how is “no result” represented?**

| Situation | Reasonable Output | What to Avoid |
| --- | --- | --- |
| Valid grade calculation | Final score, pass status, reason | Printing only `"OK"` without stating meaning |
| Search finds no record | “Not found” value or empty list per contract | Fabricating a record to avoid returning empty |
| Input has wrong type | Handleable data validation error | Returning `0` as if calculation succeeded |
| External service unresponsive | Dependency error state, possibly retryable | Reporting “ineligible” when eligibility was never checked |

**Failing business eligibility** and **invalid data** are two different things. A student with valid scores below the threshold is a normal calculation result; sending text instead of a score is an input error. Collapsing both into `false` leaves the user unable to tell whether to fix their input or improve their academic performance.

## 5. Running Example: Evaluating Course Results

Suppose a course uses the following **illustrative** rules:

- Coursework counts for **40%**, final exam counts for **60%**.
- Both scores are **integers from 0 to 100**.
- A student **passes** when final score is **at least 60** *and* final exam score is **at least 50**.
- If failing, the program returns a reason; if input is invalid, the program reports an error rather than producing fake results.

These thresholds are chosen to illustrate design. A real system must use the course's actual grading policy.

### 5.1. Splitting the problem into Input, Process, Output

| Part | Concrete Specification |
| --- | --- |
| Input | `diem_qua_trinh` and `diem_cuoi_ky`, each an integer 0–100 |
| Process — validation | Verify correct type and range |
| Process — calculation | `diem_tong_ket = (40 × diem_qua_trinh + 60 × diem_cuoi_ky) / 100` |
| Process — decision | `dat = (diem_tong_ket >= 60) AND (diem_cuoi_ky >= 50)` |
| Output | Final score, boolean `dat`, and explanation `ly_do` |
| Errors | Wrong-type or out-of-range inputs are rejected with a reason |

Separating each step reveals data **not needed** in this evaluation: student name, avatar photo, UI theme color, or seat number. They become relevant only if the problem scope expands, e.g., saving results per account.

### 5.2. Processing diagram

```mermaid
flowchart TD
    I["Receive two scores"] --> V{"Correct type and within 0–100?"}
    V -- "No" --> ERR["Report input error"]
    V -- "Yes" --> C["Compute final score 40%–60%"]
    C --> E{"Final exam >= 50?"}
    E -- "No" --> F1["Fail: final exam score too low"]
    E -- "Yes" --> T{"Final score >= 60?"}
    T -- "No" --> F2["Fail: final score too low"]
    T -- "Yes" --> OK["Pass"]
    F1 --> O["Return result and reason"]
    F2 --> O
    OK --> O
```

Note: the “final exam score too low” branch is checked first. When a student fails both conditions simultaneously, the program selects the final exam message as the **primary reason**. If the requirement were to return **all reasons**, the output contract would need to change from a single string `ly_do` to a list of reasons.

### 5.3. Implementing the processing in a Python function

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class KetQua:
    diem_tong_ket: float
    dat: bool
    ly_do: str


def danh_gia(diem_qua_trinh: int, diem_cuoi_ky: int) -> KetQua:
    # Validate inputs before applying business rules.
    for ten, gia_tri in (
        ("diem_qua_trinh", diem_qua_trinh),
        ("diem_cuoi_ky", diem_cuoi_ky),
    ):
        if type(gia_tri) is not int:
            raise TypeError(f"{ten} must be an integer")
        if not 0 <= gia_tri <= 100:
            raise ValueError(f"{ten} must be within 0–100")

    # Use integers for exact threshold comparison.
    tong_nhan_100 = 40 * diem_qua_trinh + 60 * diem_cuoi_ky
    diem_tong = tong_nhan_100 / 100

    if diem_cuoi_ky < 50:
        return KetQua(diem_tong, False, "Final exam score below 50")
    if tong_nhan_100 < 6000:
        return KetQua(diem_tong, False, "Final score below 60")

    return KetQua(diem_tong, True, "Passed both conditions")


print(danh_gia(75, 55))
# KetQua(diem_tong_ket=63.0, dat=True, ly_do='Passed both conditions')

print(danh_gia(90, 40))
# KetQua(diem_tong_ket=60.0, dat=False, ly_do='Final exam score below 50')
```

**Why is this structure meaningful?**

1. **Input** is declared directly in parameters and type hints. In Python, type hints express intent; the runtime checks inside actually reject invalid values during execution.
2. **Validation** precedes calculation. Using `type(...) is int` also rejects `True`/`False`, because in Python booleans are a subclass of `int`.
3. **Process** covers the weighted calculation and two business conditions. Threshold comparison uses `tong_nhan_100` (an integer), avoiding reliance on floating-point representation for exact boundary checks.
4. **Output** is `KetQua` with three fixed fields; callers can display it, store it, or send it over an API.
5. The function **does not read files, access the network, or write to databases**. Given the same valid inputs and rules, it produces the same output, making the logic easy to test.

`frozen=True` prevents reassigning attributes on the result object after creation via `dataclass` semantics. That supports treating the result as a computed value; however, it does not automatically make nested mutable objects immutable.

### 5.4. Verifying results and boundary cases

| Coursework | Final Exam | Final Score | Expected Result | Explanation |
| ---: | ---: | ---: | --- | --- |
| 75 | 55 | 63 | Pass | Both thresholds met |
| 90 | 40 | 60 | Fail | Final score enough, but final exam below 50 |
| 40 | 70 | 58 | Fail | Final exam enough, but final score below 60 |
| 50 | 50 | 50 | Fail | Below final score threshold |
| 100 | 100 | 100 | Pass | Upper boundary values |
| 0 | 0 | 0 | Fail | Lower boundary values |
| 120 | 90 | — | Data error | Coursework score out of range |
| `"75"` | 55 | — | Type error | String must be parsed before calling function |

This table is simultaneously a specification-level **test suite**. Do not test only the happy path: invalid inputs, exact threshold values, and cases where one condition passes while another fails catch defects much better.

### 5.5. Where does external input/output live?

Imagine a web UI sending JSON:

```json
{
  "diem_qua_trinh": 75,
  "diem_cuoi_ky": 55
}
```

A service can be organized as follows:

```text
HTTP request
  → read JSON and check required fields
  → parse/normalize values
  → call danh_gia(75, 55)
  → serialize KetQua to JSON response
  → send HTTP response
```

Illustrative success output:

```json
{
  "diem_tong_ket": 63.0,
  "dat": true,
  "ly_do": "Passed both conditions"
}
```

The server can map type or range errors to HTTP 400 or 422 depending on the API contract. That mapping belongs in the **HTTP interface layer**, while `danh_gia` handles only evaluation rules. If switching from a web UI to a CLI tool, the calculation rules remain reusable.

## 6. Distinguishing Data Flow from Control Flow

**Data flow** shows where data comes from, how it is transformed, and where it goes:

```text
Input string → valid scores → final score → evaluation result
```

**Control flow** shows which steps execute depending on conditions:

```text
If data is invalid → report error
Else → calculate score
    If final exam < 50 → fail
    Else if final score < 60 → fail
    Else → pass
```

The two flows are related yet distinct. A data-flow view clarifies where values are produced and consumed; a decision view clarifies why a program takes a branch. Separating them helps catch two common bug classes: **bad data** reaching a step, or **wrong conditions** keeping the right step from ever running.

### Should everything be combined into a single function?

For a few-line example, one function may suffice. As a program grows, establish sensible responsibility boundaries:

| Processing Part | Responsibility | Example |
| --- | --- | --- |
| Ingestion & conversion | Receive external representation, convert to internal data | Read forms, JSON, CSV |
| Validation | Check types, ranges, required fields | Score within 0–100 |
| Domain business rules | Compute and decide according to policy | 40%–60% weights, passing rules |
| Presentation / rendering | Format results for recipients | JSON, tables, screens, reports |
| Persistence / integration | Read/write durable state or call external services | SQL, files, APIs |

Each row does not have to map to a separate file or class. The goal is **clearly identifiable responsibilities** so changing the UI does not force editing grading rules, and changing grading rules does not force touching file-reading code across the program.

## 7. Hidden Inputs: State, Time, and the Outside World

The `O = P(I)` model is straightforward when `I` already includes every factor determining the result. In real systems, watch out for inputs not visible in the function signature.

### 7.1. Example: enrolling in a class with open seats

Suppose the requirement is: “Allow enrollment if the class has open seats.” The function takes only `ma_lop`, yet silently queries the database to check remaining seats. Two calls with the same `ma_lop` can return different results because **remaining seats** changed.

For a complete analysis, describe:

- **Input:** class ID, student ID, enrollment state and capacity at evaluation time, permissions, business rules.
- **Process:** verify conditions; if allowed, create enrollment and update seat count consistently.
- **Output:** enrollment success or failure reason; if data is written, post-update state is also an outcome of interest.

For stateful operations, write more explicitly:

```text
(New state, Return result)
    = Process(Old state, Request, Rules)
```

This remains in the IPO spirit, now including **state transformation** rather than only values printed on screen. If two students enroll concurrently for the last seat, merely checking `so_cho_con > 0` and updating separately can exceed capacity. Databases need appropriate transaction/synchronization mechanisms to enforce rules. **Separating logic** clarifies the problem, yet does not automatically guarantee atomicity.

### 7.2. Time and configuration are data when they alter outcomes

The rule “submissions allowed before 23:59 on the deadline date” needs current date/time, time zone, and deadline definition. If a function implicitly reads the system clock, time is a **hidden input**. A cleaner design passes the evaluation timestamp into the function:

```python
from datetime import datetime


def con_han_nop(thoi_diem: datetime, han_chot: datetime) -> bool:
    if thoi_diem.tzinfo is None or han_chot.tzinfo is None:
        raise ValueError("Both timestamps must include time zone info")
    return thoi_diem <= han_chot
```

The function defines the boundary with `<=`, meaning **exactly on the deadline is still accepted** under this illustrative rule. Python compares two timezone-aware `datetime` objects on the timeline; the system must still clearly define how those timestamps are created, stored, and displayed. Passing time as a parameter also lets tests verify before/at/after deadline cases without waiting for a real clock.

Similarly, if tax rates, discount thresholds, or grading policies reside in mutable configuration, you need to track **which rule version** applied to a computed result.

### 7.3. Output can be data or external side effects

A pure computation function only produces a return value. Another workflow might simultaneously:

- Return an HTTP response.
- Write an order to the database.
- Generate a report file.
- Push an event onto a queue.

These actions are **side effects**. When modeling, clarify which actions must succeed, what happens on partial failure halfway through, and whether operations can be retried safely. A “success” output is trustworthy only when the corresponding completion conditions are met.

## 8. Connections to Logic, Algorithms, Data Structures, and Performance

Once IPO is separated, technical questions become concrete:

| Knowledge Area | Questions Emerging from IPO | Example |
| --- | --- | --- |
| **Information representation** | Which data types and units represent inputs accurately? | Integer scores 0–100; timezone-aware timestamps |
| **Logic** | Which predicates determine the outcome? | `tong >= 60 AND cuoi_ky >= 50` |
| **Algorithms** | What is the order and method of applying rules? | Validate data → compute score → evaluate conditions |
| **Data structures** | How is information stored and accessed? | Student list, dictionary keyed by ID |
| **Complexity** | As data grows, how do time and memory scale? | Evaluate each student once |
| **OS / Networking** | Over what environment are inputs and outputs transferred? | CSV files, HTTP requests |
| **Databases** | Which state does input come from, and how does it change? | Grade tables, evaluation logs |

For example, `danh_gia` processing **one student** performs a fixed number of operations, taking `O(1)` time and `O(1)` auxiliary memory for that single-item problem size. If there are `n` students and the function runs once per student, total primary operations grow linearly, `O(n)`; storing all `n` results simultaneously takes `O(n)` memory. This complexity describes **the grading step**, excluding file reading, database queries, or network transfer costs.

Thus, the IPO framework helps **define the right functionality to perform**; algorithms and data structures execute that functionality at appropriate cost.

## 9. Common Thinking Mistakes When Separating IPO

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Considering only user-typed fields | Missing state, configuration, time | List every factor capable of changing the outcome |
| Defining “output” as a vague message | Unclear how to consume or test | Specify fields, types, meanings, units |
| Mixing input validation with pass criteria | Cannot tell bad data from business failure | Design two distinct categories of outcomes |
| Writing rules with vague words | Implementers interpret differently | Turn into explicit conditions, thresholds, exceptions |
| Putting all processing in the UI | Hard to reuse and test logic | Place core rules in functions or services with clear contracts |
| Using stale data to decide stateful writes | Wrong results under concurrency | Define transactions and consistency mechanisms |
| Ignoring boundary values | Off-by-one errors between `>=` and `>` | Test just below, exactly at, and just above thresholds |

A useful self-check question: **If the UI, data source, or storage target changes, can the business formula/conditions still be reused?** If the answer is “no” even though the policy did not change, the code may have coupled responsibilities too tightly.

## 10. Practice Exercises

### Exercise 1 — Separate IPO for a vending machine

Specification: “A vending machine accepts the money inserted by a buyer and the item price. The machine sells only when money is sufficient; if sold, it returns the change.”

Write down **Input, Process, Output, and error cases**. What must be considered if the machine **lacks sufficient small change** to give back?

**Hint:** inserted money and price are data; checking sufficiency and computing change are rules; outputs can be a successful sale with change or no sale with a reason. When considering change-making capability, the counts of each denomination inside the machine become required input/state. Having enough total money does not guarantee the transaction can complete.

### Exercise 2 — Changing grading requirements

Keep the illustrative rules in Section 5 and add: “If a student was absent from the final exam, the result is *Ineligible for evaluation*, even if a placeholder score of 0 is stored.”

Identify:

1. The new input to add.
2. Which condition must be checked first.
3. How the output contract must change to distinguish “ineligible for evaluation” from “fail.”

**Hint:** a value `diem_cuoi_ky = 0` cannot distinguish **took the exam and scored 0** from **absent**. You need an attendance status or result status code, and an output status with more than two possibilities.

### Exercise 3 — Checking counterexamples

A deadline checker takes only `han_chot` and implicitly reads the server clock. Show why two calls with the same `han_chot` can yield different results. Rewrite the function inputs so you can accurately test **before**, **at**, and **after** the deadline.

**Hint:** make `thoi_diem` a parameter and specify time zones; define the boundary comparison operator, such as `thoi_diem <= han_chot`.

### Exercise 4 — Designing contract-based tests

From `danh_gia`, write at least **six** more test cases, including: exact final score threshold, exact final exam threshold, wrong type, out of range, both conditions met, and only one condition met.

**Hint:** for thresholds, test values **equal to the threshold** to distinguish `>=` from `>`. For input errors, verify that the program raises the expected error type rather than merely checking that something was returned.

## 11. Pre-Implementation Checklist

Before writing code, answer:

1. **Input:** Have you listed all data affecting the result, including state, time, and configuration?
2. **Valid Input:** Are names, types, units, ranges, and missing/invalid handling clear?
3. **Process:** Are formulas, step ordering, conditions, exceptions, and thresholds sufficiently precise?
4. **Output:** Are success, business failure, not-found, and data errors clearly distinguished?
5. **State:** If writes occur, are post-processing state and consistency requirements defined?
6. **Testing:** Do you have normal cases, boundary cases, counterexamples, and invalid inputs?
7. **Changeability:** Can input/output channels change while keeping the core processing rules intact?

**Takeaway:** Separating **input data – processing rules – output results** is a crucial step from vague descriptions to well-defined computational problems. When every part has an explicit contract and boundaries, choosing algorithms, representing data, testing correctness, and connecting programs to real systems become much clearer.
