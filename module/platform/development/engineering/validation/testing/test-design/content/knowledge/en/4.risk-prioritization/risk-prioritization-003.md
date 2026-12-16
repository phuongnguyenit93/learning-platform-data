# Selecting Test Techniques Based on the Defect Type to Detect

No single testing technique detects every kind of defect well. A technique suited for data limits can miss a defect caused by event ordering; state transition testing can overlook a combination of permissions and payment methods; high branch coverage can still fail to catch an incorrect business result. Therefore, testers should start with the question **what defect can occur and what is its consequence**, then select techniques that produce the data, conditions, and execution paths capable of exposing that defect.

Defect-based design does not mean guessing at random. Testers analyze requirements, defect history, architecture, data, and usage patterns to form hypotheses about defects. Each hypothesis must be translated into a test with preconditions, inputs, actions, expected results, and observable evidence. When multiple risks exist, prioritize testing based on likelihood and impact.

After this lesson, learners can:

- Identify common defect types from requirements, data, and processing flows.
- Choose equivalence partitioning, boundary value analysis, decision tables, state transitions, combinatorial techniques, or white-box techniques according to the failure mechanism.
- Combine error guessing, checklists, exploratory testing, and resilience testing to expand scope.
- Estimate risk and sequence test execution with clear justification.
- Write test cases capable of detecting specific defects and traceable to requirements or risks.

## 1. Start from the Defect Type, Not the Technique Name

A requirement describes desired behavior. Testers need to think further about how that behavior could be implemented incorrectly. For example, the requirement "orders receive a 10% discount when the item subtotal reaches at least 1,000,000 VND" could suffer from the following defects:

- Using the wrong comparison operator, causing an order of exactly 1,000,000 VND to miss the discount.
- Calculating the total after shipping fees instead of before shipping fees.
- Applying the discount twice when the customer resends the request.
- Miscombining a promo code with a membership tier.
- Rounding amounts incorrectly or using the wrong currency unit.
- Computing the right amount but displaying or saving the wrong value on the invoice.

These defects have different mechanisms. Boundary value analysis fits comparison operator errors; decision tables fit combined conditions; state transition or idempotency testing fits resent requests; data testing and output reconciliation fit rounding or invoice-saving errors.

Therefore, do not choose a technique just because the team is familiar with it. Identify the likely defect type, the evidence to observe, and the technique that creates conditions for the defect to surface.

### 1.1. Distinguishing Defect Sources and Defect Types

A defect can originate from multiple sources:

| Defect Source | Example | Signs to Look For |
|---|---|---|
| Ambiguous requirements or rules | Unclear whether a threshold includes the exact boundary value | Two people interpret the same requirement in two different ways |
| Design or modeling | Missing expired state or missing rule for duplicate actions | A real-world event has no corresponding system behavior |
| Source code | Wrong condition, incorrect variable update, skipped branch | Wrong result along a specific execution path |
| Data | Empty, malformed, duplicate, or inconsistent data | Defect appears only with a certain data class |
| Integration | API contract mismatch, delayed or duplicate messages | Two components interpret the same data differently |
| Environment and operations | Network loss, disk full, clock drift, slow service | System misbehaves when operational conditions change |
| People and process | Users act out of sequence or skip steps | Actual usage flow differs from the ideal flow |

Classifying sources helps locate where to investigate. Classifying defect types helps select how to design tests. An integration defect, for instance, could be a data error, event-ordering error, timeout error, or authentication error; each type requires a different test.

### 1.2. Formulating a Defect Hypothesis

A defect hypothesis can be written using the template:

> When **condition or event X** occurs, the component may **incorrectly perform Y**, causing **observed outcome Z** to differ from the rule.

Example: "When a customer resends a payment request after a network timeout, the system may record the transaction twice, causing the amount to be debited twice." This hypothesis suggests testing resends with the same request ID, checking idempotency, and reconciling transaction counts and final amounts.

Hypotheses must be grounded in explainable rules, architecture, or experience. If the desired business outcome is unknown, write down a question to confirm. Do not invent an undocumented policy and treat every result differing from personal assumptions as a defect.

## 2. Mapping Defect Types to Suitable Techniques

The following table is a starting point for selection. One defect type may require multiple techniques; one technique may also detect multiple defect types. Adapt based on system characteristics and the evidence the team can collect.

| Defect Type to Detect | Suitable Technique | Why It Fits |
|---|---|---|
| Invalid values, empty data, invalid data | Equivalence partitioning, data validation testing | Selects representatives from groups handled identically and groups that are rejected |
| Wrong limits, off-by-one, wrong comparison operator | Boundary value analysis | Focuses right below, exactly at, and right above thresholds |
| Wrong behavior when multiple business rules combine | Decision tables, cause-effect graphing | Covers combinations of conditions and corresponding actions |
| Wrong state, missing or unauthorized transition | State transition testing | Checks current state, event, conditions, and next state |
| Errors when multiple input factors combine | Pairwise or combinatorial testing | Deliberately selects combinations to detect interaction defects |
| Incorrect sequence across multiple steps or roles | Scenario/use-case testing, interaction diagrams | Checks action sequences and outcomes across an end-to-end process |
| Unexecuted code branches, wrong conditions, or bad data flows | Statement, branch, condition, MC/DC, and data-flow coverage | Selects data from code structure to execute critical paths |
| Unusual defects seen before or undocumented | Error guessing, checklists, exploratory testing | Leverages defect history and tester insight |
| Timeouts, network loss, service errors, faulty recovery | Fault injection, resilience/recovery testing | Actively induces failure conditions and observes recovery and consistency |
| Duplicate processing, delayed or out-of-order messages | State transition, integration, and idempotency testing | Generates duplicate/delayed event sequences and verifies final state |
| Permission violations or data exposure | Permission decision tables, risk-based testing, security testing | Covers roles, resources, actions, and trust boundaries |
| Wrong calculations or data conversions | Partitioning, boundary values, independent oracle testing | Checks value domains, precision, and consistency across representations |

Do not treat the table as a rigid rule. For example, a double-payment defect can be detected using scenario tests, state tests, integration tests, and data invariant checks. Choose the approach matching the risk and testing level.

## 3. Selecting Techniques for Data and Limit Defects

### 3.1. Equivalence Partitioning: Input-Group-Dependent Defects

Equivalence partitioning divides the data domain into groups the system is expected to process identically. This technique fits when there are many values but relatively few actual handling paths.

For example, a system applying promo codes for customers might have these partitions:

| Data Field | Valid Partition | Invalid or Special-Handling Partition |
|---|---|---|
| Promo code | Active code applicable to items in the order | Non-existent, expired, revoked, or inapplicable code |
| Email | Properly formatted address per product rules | Empty, malformed, or exceeding supported length |
| Quantity | Positive integer within permitted range | 0, negative, decimal if unsupported, or over limit |
| Membership tier | Valid and active tier | Non-existent, expired, or missing tier data |

Pick one or a few representative values per partition. If partitions can interact, combine with decision tables or combinatorial techniques. Avoid picking only a single value across a partition if internal sub-boundaries or sub-rules exist inside it.

### 3.2. Boundary Value Analysis: Defects at Limits

Boundary value analysis fits limits on amounts, quantities, lengths, sizes, time, or attempt counts. For a discount threshold starting at 1,000,000 VND, the values to examine are:

- 999,999 VND: just below the threshold.
- 1,000,000 VND: exactly at the threshold.
- 1,000,001 VND: just above the threshold.

If the total is stored in the smallest currency unit, identify the corresponding boundary unit. For a valid range of 1 to 10 items, test 0, 1, 2, 9, 10, and 11. Exact boundary values are especially important because defects often stem from confusing `>` with `>=`, `<=` with `<`, or rounding before comparing.

For time, determine clock precision. If the system resolves down to milliseconds, use `T - 1 ms`, `T`, and `T + 1 ms`; if accurate only to seconds, use seconds. Control time in tests rather than waiting on a real clock.

### 3.3. Testing Formats, Value Domains, and Combined Data

Beyond valid/invalid partitions, check differences in types, formats, precision, and normalization rules. Examples: amounts sent as integers vs. strings; thousand separators; Unicode characters; leading/trailing whitespace; time zones; negative signs; null values vs. omitted fields.

If the same data passes through multiple components, verify values before and after conversion. An independent oracle—such as recalculating the total using a business-confirmed formula—can catch defects present in both calculation and validation logic.

## 4. Selecting Techniques for Business Conditions and Interactions

### 4.1. Decision Tables: Condition-Combination Defects

Decision tables fit when actions depend on multiple conditions. For example, discount eligibility depends on order total, promo code status, and membership tier:

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| Order total reaches 1,000,000 VND? | Yes | Yes | No | Yes | Yes |
| Promo code is active? | Yes | No | Yes | Yes | Yes |
| Code applies to items in order? | Yes | — | — | No | Yes |
| Membership tier is eligible? | Yes | — | — | — | No |
| **Apply discount?** | Yes | No | No | No | No |
| **Rejection reason (if any)** | — | Expired/inactive code | Below threshold | Code inapplicable to order | Ineligible tier |

This hypothetical example helps separate single-condition errors from condition-precedence errors. When designing tables for a real system, add rules such as whether customers can stack codes, whether codes have usage caps, and whether tiers alter thresholds. Impossible combinations or rules with identical outcomes can be collapsed when justified.

### 4.2. Pairwise and Combinatorial Testing: Multi-Factor Interaction Defects

A feature may accept many data dimensions: browser, operating system, payment method, customer type, product type, language, and network state. Testing every combination can be very expensive. Pairwise selects a test set so that every pair of values between any two factors appears at least once.

For example, a checkout page supports three browsers, two operating systems, and three payment methods. Full testing requires 3 × 2 × 3 = 18 combinations. A pairwise set can reduce the number of combinations, though the exact count depends on constraints and the generation algorithm.

Pairwise is useful when many defects stem from two-factor interactions. It does not guarantee detection of defects that occur only when three or more factors combine. If specific risks exist, add higher-order combinations based on defect hypotheses. For example, a defect occurring only when a specific browser uses a specific payment method on a slow network needs a dedicated test.

Before generating combinations, identify invalid pairings. Do not include a payment method unsupported for an order type unless the goal is to verify that the system rejects it properly.

### 4.3. Cause-Effect Graphing and Combinatorial Analysis

Cause-effect graphs represent logical relationships between input conditions and outputs. They are helpful when there are multiple conditions, negations, AND/OR logic, or mutual dependencies. From the graph, decision tables can be derived and representative tests selected.

Combinatorial techniques should be used when there are multiple independent or nearly independent input factors. Choose the interaction strength based on defect history, architecture, and impact. Pairwise is a coverage level, not proof that all interactions have been tested.

## 5. Selecting Techniques for State, Sequence, and Timing

### 5.1. State Transition Testing: Lifecycle Defects

When outcomes depend on current state and event history, use a state model. For example, an order may pass through:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Submit order
    PENDING_PAYMENT --> PAID: Payment succeeds
    PENDING_PAYMENT --> CANCELLED: User cancels
    PENDING_PAYMENT --> EXPIRED: Payment expires
    PAID --> FULFILLING: Begin fulfillment
    FULFILLING --> SHIPPED: Hand over for shipping
    SHIPPED --> DELIVERED: Delivered successfully
    PAID --> REFUNDED: Refund per policy
```

Potential defects include: an order transitioning to `SHIPPED` without payment, a canceled order still accepting payment confirmation, a delivered order reverting to awaiting payment, or a late-arriving event overwriting a newer state.

Test design should cover important states, valid transitions, invalid transitions, and risky transition sequences. Verify both final state and side effects such as inventory, invoices, notifications, and payment transactions.

### 5.2. Scenario / Use-Case Testing: Multi-Step Sequence Defects

Scenario testing fits user workflows or processes spanning multiple components. Example: select item, apply code, enter address, choose shipping, pay, receive confirmation. This technique detects defects that appear only after a sequence of actions—for example, changing the address after calculating shipping fees without recalculating the total.

Design at least these scenario types:

- Main flow completing successfully.
- Alternative flows with different conditions.
- Exception flows such as invalid data or service rejections.
- Flows involving cancellation, navigating back, retrying, or resuming after interruption.
- Flows with different roles or different permissions.

Do not test only the ideal path. Defects commonly emerge when users navigate back to a previous step, open multiple tabs, resubmit an action, or change data mid-flow.

### 5.3. Timing, Duplicate Events, and Out-of-Order Events

Asynchronous systems can receive delayed, duplicate, missing, or out-of-order messages. Design tests for sequences such as:

- Sending a payment request, client-side timeout, then resending with the same request ID.
- Receiving payment success notification twice.
- Receiving failure notification after already receiving success.
- Receiving an expiration event almost simultaneously with a payment event.
- External service responding after the request was canceled.

Verify idempotency when the contract requires duplicate operations to create no extra side effects. Verify event ordering when the system must preserve sequence or handle stale events without corrupting newer state. Reconcile transaction counts, amounts, states, and emitted events.

### 5.4. Concurrency Testing: Contention and Race Condition Defects

Concurrency testing fits when multiple requests can read or update the same resource. Common defects include two requests both seeing an available slot and both recording reservations, two operations subtracting inventory simultaneously, or two payments passing a state check at once.

To create repeatable tests, prepare multiple requests from different users targeting the same resource and use a synchronization point so they start nearly simultaneously. For example, send 10 requests from 10 users to reserve a single remaining slot. Under the rule "one slot has only one holder," the expected outcome is exactly one accepted request; the remaining requests are rejected or receive the specified outcome. Check final state, valid reservation count, and inventory count.

For payments, test two requests with the same idempotency key and two requests with different keys if permitted by contract. Verify actual debits, recorded transactions, and order state. Tests can be repeated with varying completion orders to increase detection of schedule-dependent defects. Do not rely on a single passing run to conclude that race conditions have been eliminated.

## 6. Selecting Techniques for Code Structure and Data Flow

When source code is accessible and the goal is to find defects in internal structure, use white-box techniques to select execution paths.

| Structural Defect Type | Suitable Technique | Verification Question |
|---|---|---|
| Important statement unexecuted | Statement coverage | Were update or error-handling statements executed? |
| Processing branch missed | Branch/decision coverage | Were both true and false outcomes of each decision executed? |
| Sub-condition mishandled | Condition coverage | Did each atomic condition take both true and false values? |
| Sub-condition does not independently affect outcome as expected | MC/DC | Can each condition independently alter the decision outcome while holding other conditions appropriately? |
| Wrong path or loop behavior | Path/basis-path and loop testing | Were key paths and 0, 1, and multiple loop iterations tested? |
| Variable assigned or used wrongly | Data-flow testing | Are values initialized, updated, and used properly along paths? |
| Logic defect missed by tests | Mutation testing to evaluate test suite | When a deliberate small change is introduced in code, do tests detect it? |

Code coverage shows which structural parts ran; it does not by itself prove outcomes are correct. Mutation testing also does not replace designing tests from requirements. It helps evaluate whether a test suite is sensitive to deliberate faulty changes. Verify outputs and business states alongside coverage metrics.

## 7. Selecting Techniques for Operational Failures and Resilience

A system may behave correctly under ideal conditions yet fail when external services are slow, networks drop, or resources are exhausted. For these risks, proactively induce fault conditions in a controlled test environment.

### 7.1. Fault Injection

Fault injection deliberately induces errors in a component or connection, for example:

- Making the payment service return timeouts or 5xx errors.
- Dropping network connectivity after a request is sent but before the user receives a response.
- Returning missing fields or malformed data from a dependent service.
- Slowing responses to test timeouts and retries.
- Making a service temporarily unavailable and then restoring it.

The goal is to verify that the system maintains consistency, reports accurate messages, retries safely, and recovers per policy. For instance, a timeout must not leave an order reported as failed while still debiting funds; when retrying, the system must not create a second transaction if the request shares the same idempotency key.

### 7.2. Recovery and Consistency Testing

After faults clear, verify whether the system returns to a valid state. Confirm pending jobs are processed, data is not duplicated, transactions are not orphaned, and users can continue or receive clear instructions.

Do not check only error messages. Inspect order state, balances, transactions, inventory, queues, and emitted events at appropriate layers. If a multi-step operation cannot complete atomically, verify compensation mechanisms or intermediate states per design.

### 7.3. Risk-Based Security Testing

When risks involve access permissions or sensitive data, combine permission decision tables with trust-boundary violations. Build a role, resource, and action matrix; test unauthorized users, expired permissions, cross-account access, and tampering with resource identifiers in requests.

The appropriate technique depends on defect type: decision tables help cover permission combinations; scenario testing reveals workflow flaws; exploratory testing uncovers anomalous behavior; specialized security testing verifies attack classes. Give high priority to defects that could expose data, alter transactions unauthorizedly, or bypass access controls.

### 7.4. Error Guessing, Checklists, and Exploratory Testing

When requirements do not exhaustively describe how users might act or defect history points to unpredictable situations, use experience to generate additional hypotheses. Examples for payments: a user opening two tabs, navigating back after paying, resubmitting while the browser hangs, modifying the cart mid-payment, or closing the browser right after confirming.

Checklists help systematically review commonly overlooked areas: empty and malformed data, thresholds, permissions, duplicate submissions, timeouts, late notifications, recovery, and post-cancellation data. Exploratory testing lets the tester adjust next steps based on just-observed signals. Each session should have a clear goal, scope, and timebox; record data, actions, outcomes, and evidence. When a defect is found, convert that scenario into a reproducible regression test.

Experience generates hypotheses, not product policy. If no oracle exists, record questions to confirm with the business owner or integration contract.

## 8. Combining Techniques in a Payment Example

Consider an illustrative requirement: an order is paid once; on successful payment, the order transitions to `PAID`; if the payment service times out, the user can retry; the same request ID must not create duplicate transactions. A matrix can be built as follows:

| Defect Hypothesis | Technique | Data or Action Sequence | Evidence to Check |
|---|---|---|---|
| Wrong amount at discount threshold | Boundary value analysis | Subtotal just below, at, and just above threshold | Subtotal, discount, and amount sent to payment gateway |
| Promo code miscombines with membership tier | Decision tables | Combinations of active code, tier, and order conditions | Application decision and rejection reason |
| Two payment requests both accepted | Concurrency testing and data invariants | Same order, same or different request IDs, sent nearly simultaneously | Transaction count and total amount recorded |
| Order accepts event in wrong state | State transition | Send payment success after order is canceled | Final state, transaction, and compensating action |
| Retry after timeout creates second transaction | Scenario, idempotency testing, fault injection | Send request, drop response, resend same ID | Only one valid transaction; consistent state |
| Timeout-handling branch untested | Branch coverage and integration fault testing | Force service to return timeout, error, and slow response | Error-handling branch executes; business outcome correct |
| Unauthorized role can view invoice | Permission decision table, security testing | Roles accessing invoices of another account | Request rejected; no data exposed |

The matrix highlights gaps: if only boundary tests exist, the team has not tested retries after timeout; if only state tests exist, the team may not have tested permission combinations or currency conversion errors. Select a test suite covering the failure mechanisms meaningful to the system.

## 9. Risk-Based Test Prioritization

Not all tests have equal priority. When time or environment capacity is constrained, the team must test defects with high likelihood and severe consequences first.

### 9.1. Risk Assessment

A simple approach is two-dimensional evaluation:

- **Likelihood:** how easily it occurs based on complexity, recent changes, defect history, usage frequency, and integration count.
- **Impact:** damage if the defect occurs, considering users, data, finances, security, operations, legal compliance, and reputation.

A qualitative matrix can be used:

| Likelihood / Impact | Low | Medium | High |
|---|---|---|---|
| Low | Low | Medium | High |
| Medium | Medium | High | Very high |
| High | High | Very high | Very high |

The matrix only aids discussion and ordering. The team must record reasons for ratings rather than treating colors or scores as absolute truth. Security, safety, legal, or data-loss risks may require high priority even if probability is rated low.

### 9.2. Factors Increasing Priority

- Features used frequently or on core revenue flows.
- Defects capable of causing financial loss, data loss, unauthorized access, or widespread disruption.
- Recently changed components, high complexity, or defect history.
- Involvement of multiple services, protocols, or owning teams.
- Defects hard to detect after release or hard to recover from.
- Timing boundaries, concurrency, or error-prone intermediate states.
- Mandatory security, privacy, or compliance requirements.

### 9.3. Execution Sequencing

A practical ordering:

1. Check core flows and key invariants to confirm baseline functionality works.
2. Check high-impact defects: duplicate transactions, wrong permissions, data loss, wrong amounts, or bypassed state guards.
3. Check boundaries and condition combinations in critical rules.
4. Check integration failures, timeouts, retries, late events, and recovery.
5. Expand to uncommon combinations, environment differences, and exploratory cases.

This sequence should adapt to context. A small change in access control may put security tests first; a release modifying only fee calculation may prioritize calculation and boundary tests.

## 10. Writing Defect-Focused Test Cases

A good test case clearly states the defect it can detect. Minimum structure includes:

- **ID and objective:** unique identifier, describing the defect type or rule to verify.
- **Traceability:** related requirement, risk, or defect hypothesis.
- **Technique:** how data or paths were selected and why.
- **Preconditions:** state, data, permissions, and environment.
- **Inputs and execution steps:** concrete values, action sequence, timing, or fault injection method.
- **Expected result:** response, final state, data, and side effects.
- **Evidence:** logs, transaction IDs, records, or observations sufficient to conclude.
- **Priority:** risk level and rationale.

Example test case for the payment retry after timeout hypothesis:

| Attribute | Content |
|---|---|
| ID | TC-PAY-RETRY-001 |
| Objective | Detect duplicate payment transaction recording after timeout and retry |
| Risk | Customer is debited twice for the same order |
| Technique | Scenario, fault injection, and idempotency checking |
| Preconditions | Order is awaiting payment; test payment gateway can simulate timeout; unique request ID exists |
| Data | Order O-100; amount 500,000 VND; request ID PAY-100 |
| Execution steps | Send payment PAY-100; drop response after gateway processes it; resend PAY-100; query transaction status |
| Expected result | Only one valid debit at the payment gateway and one transaction recorded internally; order state is consistent; total amount is 500,000 VND |
| Evidence | Gateway and internal transaction IDs, amount, debit count, order state, and retry response |
| Priority | High because it can cause direct financial loss |

This test can detect duplicate transaction errors, but does not prove every type of retry works correctly. Additional cases are needed for retries when the request never reached the gateway, retries with a different ID, duplicate notifications, and out-of-order notifications if those scenarios are within risk scope.

## 11. Evaluating the Effectiveness of Technique Choices

After running tests, evaluate whether the techniques produced useful evidence:

- Did the test actually trigger the intended condition or path?
- Was the expected result derived from confirmed requirements or policies?
- Did the test detect a specific defect, or merely prove the action did not crash technically?
- Are there uncovered data values or conditions within the same risk group?
- Is the test reliably repeatable with sufficient evidence for investigation?
- When requirements or code change, can we identify which tests need rerunning?

When a defect is found, record the defect type, root cause, trigger conditions, and regression test. Use that information to update checklists, defect hypotheses, and priorities for future test cycles. A real defect is data that improves future technique selection.

Do not rely solely on test counts, pass rates, or code coverage percentages to conclude quality. These metrics must be read alongside tested risk levels, detected defect types, test stability, and remaining gaps.

## 12. Common Misconceptions

**"One good technique can detect every defect."** Each technique targets a specific failure mechanism or input type. Combine multiple techniques based on risk.

**"Pairwise means all combinations have been tested."** Pairwise ensures designed pairs of values appear, not that all three-way or higher combinations or all business rules have been verified.

**"100% branch coverage means the feature is correct."** Branch coverage only shows that decision outcomes executed. Business results, boundary data, condition combinations, and integration behavior still require verification.

**"Negative tests only need to check the error code."** Verify that state is not altered unauthorizedly, no stray side transactions occur, and no data is exposed.

**"Rare defects can be ignored."** Low frequency does not mean low risk. A rare defect causing financial loss or privilege escalation may warrant very high priority.

**"Every outcome can be inferred from experience."** Experience produces hypotheses. Unclear rules must be confirmed before serving as an oracle.

## 13. Knowledge Self-Check

1. A quantity field allows values from 1 to 20. Which technique is best suited to detect limit defects, and which values should be selected?
2. Discount amounts depend on subtotal, membership tier, and code status. Which technique helps cover condition combinations?
3. An order receives a payment success notification after being canceled. Which model or technique should verify the behavior?
4. An application supports multiple browsers, operating systems, and payment methods. When combinations grow large, what does pairwise help with, and what does it not guarantee?
5. The payment service processed a request, but the response was lost. How should a test be designed to detect duplicate transactions?
6. Why might a data-loss risk receive high priority even when its likelihood is rated low?

**Suggested Answers:**

1. Use boundary value analysis; test 0, 1, 2, 19, 20, and 21 if the valid domain is 1 to 20.
2. Use a decision table or cause-effect graph; specify condition combinations and expected actions.
3. Use state transition testing and late-event testing; verify the order does not revert unauthorizedly to confirmed state and check payment side effects.
4. Pairwise reduces test count by ensuring every pair of factor values appears; it does not guarantee detecting defects that appear only in combinations of three or more factors.
5. Use a scenario combining fault injection and idempotency testing; resend the same request ID and verify only one valid transaction exists.
6. Because consequences can be severe, hard to recover from, or affect many users; prioritization must weigh both likelihood and impact.

## 14. Key Takeaways for Technique Selection

- Identify defect types and potential failure mechanisms before choosing techniques.
- Use partitioning for data groups, boundary values for thresholds, decision tables for combined conditions, and state transitions for history-dependent behavior.
- Use pairwise to reduce combinations, but add higher-order combinations when risk demands.
- Use scenarios for multi-step workflows, white-box techniques for code structure, and fault injection for operational failures.
- Define the oracle, final state, and side effects so tests yield conclusive evidence.
- Prioritize by likelihood, impact, recovery difficulty, and compliance requirements.
- Log actual defects and update regression tests, checklists, and defect hypotheses.
