# Distinguishing Code Faults, Error States, and Observable Failures

In the **Testing and Debugging** chapter, three concepts need to be distinguished: **fault/defect**, **error**, and **failure**. They are related to each other but describe different aspects of a system:

- **Fault/defect in code or design:** part of an implementation, rule, or design that can cause a program to behave incorrectly under certain conditions.
- **Error state during execution:** part of the internal state that has deviated from the correct state according to requirements or specifications.
- **Observable failure:** a service or system delivering behavior different from what was promised at the boundary under consideration.

For example, writing the wrong comparison operator in a promotion condition is a **fault**; the `eligible` variable taking an incorrect value during a run is an **error state**; and the customer receiving an incorrect total amount is a **failure**. To test and debug effectively, one must trace backward from what is observed to the state that went wrong, and then to the underlying cause.

This is also how computer science thinking is applied in software: logic determines true–false conditions; algorithms and data structures determine how state transforms; operating systems, networks, and databases introduce additional sources of state changes or disruptions. The same observable failure can originate from many different layers.

## 1. Three concepts and their boundaries

| Concept | Question answered | Where does it live? | Example in a sales application |
| --- | --- | --- | --- |
| **Fault / defect** | What in the design/implementation has the potential to cause an error? | Source code, specification, configuration, data structures, or system components | Using `subtotal > 100` even though the rule is a discount for 100 and above |
| **Error (error state)** | In a specific execution, what information or state has deviated? | Internal state: variable values, memory, database, processing flow | With `subtotal = 100`, `eligible = False` instead of `True` |
| **Failure** | What wrong behavior manifests in the service relative to requirements? | Output or the service boundary being observed | The system reports 100 to pay instead of 90 |

In Vietnamese, all three are sometimes loosely called "lỗi" ("bug/error"). In technical documentation, it is better to specify **a fault in code**, **an error state**, or **a functional failure** to avoid arguing over two different phenomena.

Some testing literature also uses the term **error/mistake** for a *human mistake* during analysis, design, or programming. Therefore, definitions must be read in context. In this lesson, **error** is used in the sense of *an incorrect internal state* when discussing the **fault → error → failure** chain; an incorrect human action will be explicitly called a **human mistake**.

**Important distinction:** an exception such as `ValueError`, `TypeError`, or a "500 Internal Server Error" message is a technical signal; by itself it does not tell you whether you are looking at a fault, an error state, or a failure. If an API is designed to return status 400 when input data is invalid, returning 400 according to the contract can be the expected behavior, not a failure.

### 1.1. Cause and propagation diagram

```mermaid
flowchart TD
    A[Human mistake or external incident] --> B[Fault: defect / cause]
    B --> C{Trigger condition occurs?}
    C -- No --> D[Fault is not triggered]
    C -- Yes --> E[Error: internal state deviates]
    E --> F{Does deviation reach the service boundary?}
    F -- No --> G[Deviation is masked, corrected, or not yet exposed]
    F -- Yes --> H[Failure: observable behavior is wrong]
```

The diagram depicts a common chain, **not an inevitable rule**. A fault can exist for a long time without being triggered; an error state can be detected and handled before causing a failure. Conversely, a failure can occur due to network disconnection, running out of disk space, power loss, or an external component violating its contract, even if the code of the function under consideration contains no corresponding fault.

The concept of the **observation boundary** is also important. For a single function, an incorrect return value is already a failure of the function. For the whole system, the calling layer may detect an invalid value, retry, or return a valid fallback response; in that case, the user might not see a failure of the overall service.

## 2. Complete example: incorrect discount condition

Suppose a business rule states: "An order with a subtotal **of 100.00 or more** receives a 10% discount; below 100.00 receives no discount." The example uses Python and `Decimal` to represent money; assume the input is a non-negative `Decimal` with two decimal places, and taxes, fees, or other currencies are not considered yet.

Initial code snippet:

```python
from decimal import Decimal

def amount_due(subtotal: Decimal) -> Decimal:
    eligible = subtotal > Decimal("100.00")  # Fault in comparison operator
    rate = Decimal("0.90") if eligible else Decimal("1.00")
    amount = subtotal * rate
    return amount
```

According to the specification, the required condition is `subtotal >= Decimal("100.00")`. For the case `subtotal = Decimal("100.00")`, we can trace step by step:

| Step | Expected value | Actual value in code |
| --- | --- | --- |
| Input `subtotal` | `Decimal("100.00")` | `Decimal("100.00")` |
| `eligible` | `True` | `False` |
| `rate` | `Decimal("0.90")` | `Decimal("1.00")` |
| `amount` | `Decimal("90.0000")` | `Decimal("100.0000")` |
| Return result | 90.00 | 100.00 |

Notice three distinct points in time:

1. **The fault already exists in the code** the moment `>` was written instead of `>=`, even before running the program.
2. When the input is exactly 100, the condition is evaluated and the `eligible` variable first receives an unexpected value. That is the **error state**; `rate` and `amount` continue to carry the deviation.
3. When the function returns 100 instead of 90, the caller receives a result that violates the contract. That is a **failure of the function**.

If the input is 120, both `>` and `>=` evaluate to true. The fault still exists in the code, but that execution does not cause a deviation from the discount rule. This is why a test suite containing only "typical values" easily misses boundary bugs.

### 2.1. Fixing the actual cause

For this example, fix the condition directly:

```python
from decimal import Decimal

def amount_due(subtotal: Decimal) -> Decimal:
    eligible = subtotal >= Decimal("100.00")
    rate = Decimal("0.90") if eligible else Decimal("1.00")
    return subtotal * rate
```

Fixing `eligible` at the source is better than patching the return value at the end with a separate condition, because the wrong initial condition may also affect other branches. In a real system, one must confirm the discount rules, rounding behavior, currency, input data types, and call sites before integrating the change.

### 2.2. When does a fault not produce a failure?

Consider three situations:

- **Not yet triggered:** The system only receives orders of 120 or more during testing; the wrong condition at 100 is not exposed.
- **Caused an error state that was masked:** A function miscalculates an intermediate value, but a subsequent branch discards that value and recalculates correctly before returning.
- **Deviation was recovered:** A sub-service returns incorrect data; a validation layer detects it, discards the data, and fetches a suitable fallback source, so the external contract is still met.

Not observing a failure during these runs **does not prove the software has no faults**. Conversely, observing a failure is not enough to pinpoint the fault's location; further observation and hypothesis elimination are needed.

## 3. From algorithms to systems: error states can reside at many layers

A program is not just local variables. Depending on the boundary, state includes memory, data structures, buffers, queues, transactions, files, caches, network connections, and processing time. The same failure "customer sees the wrong total" can originate from different causes.

| Computer science layer | Potential fault or cause | Error state that may form | Observable failure |
| --- | --- | --- | --- |
| **Logic/algorithms** | Condition `>` violates rule `>=` | Wrong discount flag | Wrong checkout price |
| **Data structures** | Updating a copy while reading stale data | Stale list/cache state | UI displays old data |
| **Database** | Missing appropriate constraints or transactions | Inventory count updated inconsistently | Two people both order the last item |
| **Concurrency** | Read–modify–write operation not synchronized | One write overwrites another's update | Total usage count is lower than successful requests |
| **Network** | Missing timeout control or duplicate response handling | Request state misread or applied twice | Payment processed twice without deduplication |
| **OS/resources** | Out-of-disk-space case not handled | File write fails, data remains only in memory | After restart, confirmed data is gone |
| **Authorization** | Permission checked in UI but missing on server | Operation processed despite lack of permission | API allows unauthorized data access |

These are **possibilities to verify**, not automatic conclusions for every case. For example, a dropped network connection is not necessarily a bug in the code; however, lacking a retry or deduplication policy when required by the contract can be a fault in fault-tolerance design.

### 3.1. Propagation of an error state

An error state can:

- **Propagate:** `eligible = False` makes `rate` wrong and then `amount` wrong.
- **Remain latent:** an incorrect record is stored in the database and only enters a report days later.
- **Be amplified:** an incorrect calculation is replicated by multiple services, increasing the number of places needing remediation.
- **Be intercepted:** an invariant check detects the error state before writing or returning to the user.
- **Be masked:** another branch causes the output to still be correct in a single run, even though the internal state was once wrong.

In a distributed system, the observation layer changes depending on who is checking. Service A may return an incorrect response to Service B, which is a failure of A. B may validate and correct it before returning to the customer, so the user interface has no failure. When writing a bug report, you must clearly specify **which component's output** is being evaluated.

### 3.2. Timing is also behavior

A failure does not have to be an incorrect value. An API that returns accurate data after 30 seconds can still fail if the contract requires a response within 2 seconds. A program that hangs, stops responding, leaks information, or loses data can also be a failure, depending on the defined requirements.

Therefore, it is useful to separate:

- **Value failure:** returned content is wrong.
- **Timing failure:** response is too early, too late, or misses a deadline in a time-constrained system.
- **Omission failure:** a required response or action does not occur.
- **Persistence failure:** the system reports data as saved, yet the data does not persist as promised.
- **Safety/security failure:** the system exposes or processes data outside the defined permission scope.

These categories describe manifestations of failures; a real case can belong to multiple categories.

## 4. What does "correct" mean? The role of requirements and test oracles

To claim there is an error or failure, one must know the **expected state/behavior**. The source that determines expectations is called a *test oracle*, which can be agreed-upon business requirements, an API contract, a reference model, a mathematical formula, an invariant, or a standard dataset.

For the discount function, the oracle is the rule "10% off for 100 and above." If a tester only looks at the code and assumes "only above 100 gets a discount," they might accept an incorrect result.

| Input | Expected result per specification | Testing significance |
| --- | --- | --- |
| 0.00 | 0.00 | Smallest case in the assumed domain |
| 99.99 | 99.99 | Immediately below the boundary |
| 100.00 | 90.00 | Right on the boundary, triggers the old fault |
| 100.01 | 90.009 when unrounded | Immediately above the boundary, checks discount rate logic |
| 120.00 | 108.00 | Typical value above the boundary |

In the table above, the illustrative function returns an **unrounded** `Decimal`. Therefore, the result for 100.01 preserves exact multiplication precision. A real product must specify when rounding occurs, the rounding mode, and the number of decimal places; only then can an appropriate oracle be built. One should not arbitrarily conclude 90.009 is wrong just because the UI usually displays two decimal places.

### 4.1. Tests that reproduce the fault

Using Python's standard library `unittest` to verify:

```python
import unittest
from decimal import Decimal

class TestAmountDue(unittest.TestCase):
    def test_below_threshold(self):
        self.assertEqual(
            amount_due(Decimal("99.99")),
            Decimal("99.99"),
        )

    def test_at_threshold(self):
        self.assertEqual(
            amount_due(Decimal("100.00")),
            Decimal("90.00"),
        )

    def test_above_threshold(self):
        self.assertEqual(
            amount_due(Decimal("120.00")),
            Decimal("108.00"),
        )

if __name__ == "__main__":
    unittest.main()
```

When run against the old code, **only the test at the exact 100.00 threshold fails** among these three cases; with the fix, all three pass. A failing test does not pinpoint exactly where the fault lies; it proves that actual behavior does not match the oracle in the stated case.

A good test suite should distinguish different kinds of conditions: values immediately below/at/above boundaries, invalid data, empty data, state transitions, and external dependencies. For concurrent software, integration tests capable of producing contending execution schedules are also needed, since a race condition may not show up in a single run.

### 4.2. When the oracle is unclear

Suppose a requirement only states "large orders get 10% off" without defining where "large" begins. One cannot conclude `>` is a fault without the rule. The tester must document the assumptions and ask the decision-maker for clarification.

Similarly, a `404 Not Found` can be completely correct when a resource does not exist. A security alert can be a sign that a control is working properly. One must check against **promised behavior**, rather than equating every unusual message with a failure.

## 5. Debugging: working backward from symptom to cause

**Debugging** is the process of finding, explaining, and fixing the cause of incorrect behavior. Testing generally helps **detect** discrepancies; debugging discovers **why** the discrepancy occurred. The two activities complement each other and can interleave.

Practical workflow:

1. **Record the failure clearly.** State the function, inputs, environmental state, expected result, and actual result. For example: "`amount_due(100.00)` returns 100.00, expected 90.00."
2. **Reproduce under control.** Create the smallest example that still shows the discrepancy. Pin the code version, configuration, data, and any factors that can alter the result.
3. **Identify the first boundary that deviates.** Follow the execution flow from input through intermediate variables to output; use breakpoints, appropriately scoped logs, or assertions.
4. **Propose a hypothesis about the fault.** For example: the discount threshold condition uses `>` instead of `>=`.
5. **Verify the hypothesis.** Test the threshold case, read the contract, change the condition, and check whether the error disappears; confirm related cases are not broken.
6. **Fix the cause and add regression tests.** Add the case that triggered the failure so the bug does not easily return.
7. **Review the impact scope.** Check callers, storage, APIs, and other rules sharing the logic; monitor after integration if the system carries risk.

```mermaid
flowchart TD
    A[Observe failure] --> B[Reproduce with input and oracle]
    B --> C[Find first deviating state]
    C --> D[Hypothesize fault]
    D --> E[Experiment to distinguish hypotheses]
    E --> F{Evidence matches?}
    F -- No --> C
    F -- Yes --> G[Fix the cause]
    G --> H[Regression testing and impact check]
```

A pitfall to avoid is fixing directly where the symptom appears. If the total is wrong because `eligible` is wrong, adding UI code like "if total equals 100 then subtract 10" might temporarily fix one screen, while reports or invoices still use the old state. Fixing the cause at the responsible boundary is more consistent.

### 5.1. Using logs, debuggers, and invariants

Three tools support one another:

- **Logs/traces:** useful when bugs are hard to reproduce or span across services. Log request IDs, processing steps, check results, and appropriate error codes; avoid logging tokens, passwords, or sensitive personal information.
- **Debugger:** set breakpoints to inspect `subtotal`, `eligible`, `rate`, `amount` during the exact run. It tells you *what the state is*, though it does not by itself determine the business-correct state.
- **Assertions/invariants:** help catch constraint violations early. For example, within the valid input domain, one can check `amount <= subtotal` when the program only applies non-negative discounts. This invariant **does not catch** every bug: the old code still has `amount == subtotal`, satisfying the condition yet violating policy at 100.

If adding invariant checks for user-supplied data, use proper input validation and error-handling mechanisms, since language-level assertions can be disabled in certain run modes.

### 5.2. Root cause and causal chains

When a report displays incorrect data, a chain may appear:

```text
Revenue report is wrong (report failure)
    <- Reads wrong total record from database (error state)
    <- Payment service writes wrong total (service failure)
    <- eligible flag is wrong at threshold 100 (error state)
    <- Condition > instead of >= (fault)
```

This is a hypothesis to verify from logs, data, and code. Sometimes there are also organizational or process causes: unspecified boundary requirements, missing regression tests, or skipped reviews. Those factors help prevent recurrence but do not replace identifying the actual condition that made the software wrong.

## 6. Distinguishing symptoms, detection signals, and causes

When receiving a bug report, readers usually see **symptoms** first. One must avoid confusing symptoms with causes:

| Description received | What is this? | What needs further verification? |
| --- | --- | --- |
| "Screen shows 100 instead of 90" | Observable failure | Data returned by API, discount rule, intermediate state |
| "Variable `eligible` is `False` at 100" | Evidence of error state per spec | Why did the condition evaluate to false? |
| "Line `subtotal > 100`" | Suspected fault location | Check whether requirements include 100 |
| "Log reports `TimeoutError`" | Technical signal of operation timeout | Does timeout violate the contract, and where did it happen? |
| "API returns 400 when given negative quantity" | Potentially valid input handling per contract | Read API spec and returned message |
| "CI is red after code edit" | A check failed | Is it a behavioral test, configuration error, or environment issue? |

Several characteristics help prevent false conclusions:

- **One fault can cause many failures.** A wrong discount condition can break checkout, confirmation emails, and reports.
- **One failure can have many causes.** A wrong total can stem from input data, calculation, database writes, rounding, or stale reads.
- **An intermittently reproducing bug still needs investigation.** Timing, task ordering, network conditions, or data can affect activation.
- **Tests showing no failure provide only limited evidence.** They do not prove all states and execution paths are correct.

## 7. System example: state deviation in concurrent processing

Suppose two staff members simultaneously update the last remaining stock count of an item. Both threads read `stock = 1`, both check "in stock," and both write a stock decrement. If both orders are confirmed successfully when only one item actually exists, the system may violate the invariant "the number of confirmed orders does not exceed available stock."

Here we must distinguish:

1. **Design/implementation fault:** the ordering workflow lacks atomic operations, locks, consistency constraints, or a suitable conflict-resolution strategy.
2. **Error state:** the inventory state, order list, or confirmation data is no longer consistent with physical stock.
3. **Failure:** customers receive confirmations for unfulfillable orders, or inventory reports inaccurately reflect reality.

Not every concurrent read causes a failure. If the system uses transactions, conflict checks, or an appropriate reservation mechanism, race conditions can be handled without violating the contract. The goal of testing is to create sufficient conditions to verify that constraints hold across different execution schedules.

This example also shows that an "error state" does not necessarily reside in a single variable; sometimes it is an **inconsistent relationship across multiple records** or between distributed components. In such cases, debugging requires inspecting transactions, data versions, event histories, and operation ordering.

## 8. Practice exercises

### Exercise A — Classifying along the causal chain

A shipping fee calculator app: free shipping for 500,000 VND and above; below that, the fee is 20,000 VND. The code uses `if subtotal > 500_000`. In one execution, `subtotal = 500_000`, `free_shipping = False`, and the invoice adds 20,000 VND.

State clearly:

1. Which part is the fault, and since when has it existed?
2. Which value becomes the first error state?
3. What is the observable failure, and at which boundary is it observed?
4. If `subtotal = 600_000`, why can that run succeed even though the fault has not been fixed?
5. Which boundary test cases should be added to reproduce and prevent the bug from returning?

### Exercise B — Not every error signal is a failure

An API receives an invalid age and returns `400 Bad Request` with the message "Age must be a non-negative integer." The API contract also requires rejecting invalid data. Explain why this is **correct behavior** at the API boundary. What would turn the situation into a failure, such as the API returning 200 and saving a negative age?

### Exercise C — Error state that has not propagated outward

A program miscalculates `temp = 100` instead of 90, but before returning the result, it fetches a verified value from the database and returns 90. Identify which component has the error state, and explain why **observing no failure at the final output** does not mean the code is fault-free. If the wrong record was already written to the database before the corrective step, what else needs checking?

### Exercise D — Writing a debugging report

Write a short report following this template:

```text
Requirement/contract:
Input and environmental conditions:
Expected result:
Actual result:
Failure observation boundary:
First incorrect state (verified/unverified):
Fault hypothesis:
Experiment to distinguish hypotheses:
Fix and regression tests:
Impacted areas needing further inspection:
```

**Self-assessment criteria:** Distinguish direct evidence from hypotheses, specify one test case that triggers the fault and one that does not; describe the conditions under which an error state propagates into a failure, and recognize when to ask for clarification on the specification.

## 9. Key takeaways

A **fault** describes a potential cause residing in code, design, or a component; an **error state** describes an incorrect internal state during an execution; a **failure** describes a component's or service's behavior deviating from its contract at the observation boundary. Often there is a chain **triggered fault → error state → deviation propagation → failure**, though any link may fail to occur, be detected, be masked, or originate from the environment.

For computer science learners, this mindset connects logic, data, state, algorithms, and systems theory with testing practice. When encountering a "bug," do not rush to patch symptoms: identify the correct behavior, reproduce the wrong behavior, find the first deviating state, verify the cause, and add tests to protect the confirmed behavior.
