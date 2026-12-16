# Abstract Test Cases vs. Concrete Data-Populated Test Cases

## Learning Objectives

When designing tests, a team needs to describe the behavior to verify before picking data for a specific run. A business rule can be described generally first, then made concrete with specific accounts, data, and environment. These two levels of description are closely linked but serve different purposes.

After this lesson, learners can:

- Distinguish an abstract test case from a concrete test case.
- Identify the information required at each level: objective, conditions, data, execution steps, expected results, and postconditions.
- Transform an abstract case into one or more executable, reproducible concrete cases.
- Select representative data using equivalence partitioning, boundary values, and decision tables.
- Manage data, environments, identifiers, and traceability across specifications, concrete cases, runs, and defects.

## 1. Why Do We Need Two Levels of Description?

Suppose an online store has a rule: customers may apply a promo code when the code is valid, the cart contains eligible items, and the total value meets the minimum threshold. The description "with a logged-in customer, an eligible cart, and a valid code, applying the code is accepted and the discount amount is calculated accurately" does not state specific accounts, products, codes, cart values, or effective dates. This is an abstract test case.

To execute, the team must pick test accounts, carts, promo codes, timestamps, and specific calculated outcomes. The case populated with all those specific values is a concrete test case.

## 2. What Is an Abstract Test Case?

An **abstract test case** describes the objective or behavior to verify at a general level, independent of one specific set of data values. It defines conditions and rules that data must satisfy, and may use variables, value ranges, partitions, or constraints in place of fixed values.

An abstract case typically states:

- **Objective:** which behavior or risk needs verification.
- **Basis:** related requirements, business rules, or acceptance criteria.
- **Actors and scope:** roles, components, or interfaces under test.
- **Preconditions:** required state expressed via general conditions.
- **Abstract data:** data types, value ranges, partitions, or relationships between values.
- **Steps:** main actions to perform.
- **Expected result:** rules or properties that must hold, not necessarily a pre-calculated scalar value.
- **Postconditions:** state to preserve or change after the action.

Examples of abstract data can be:

- `cart_total` greater than or equal to `minimum_order_value`.
- `coupon_status` equals `active`.
- `customer_role` equals `authenticated_customer`.
- `remaining_uses` greater than 0.
- `product_category` belongs to the eligible group.

These expressions describe conditions a dataset must meet. They are not concrete data ready for immediate execution without specific values, accounts, and an execution environment.

### 2.1. Abstraction Does Not Mean Ambiguity

An abstract case must still be precise about behavior. The phrase "test promo code" is too generic because it fails to state what must hold true. A good abstract case may omit a specific code name, yet must state clearly that the code must be valid, the order must meet criteria, and which formula the discount calculation must follow.

Do not use abstraction to hide unclear requirements. If minimum value, rounding rules, or maximum discount caps are unknown, log questions for the business owner to confirm. Do not fill in assumptions yourself and treat them as agreed rules.

### 2.2. When Are Abstract Cases Useful?

- When analyzing requirements before test data exists.
- When describing one rule that has many representative datasets.
- When designing tests via partitioning, boundary values, or decision tables.
- When building reusable test templates across multiple accounts, products, or configurations.
- When reviewing test scope and spotting missing partitions or branches.
- When separating the test objective from how a specific environment generates data.

## 3. What Is a Concrete Test Case?

A **concrete test case** is a case instantiated enough to be executed in a defined environment. It binds abstract conditions to specific data, states, accounts, configurations, or values.

A concrete case typically needs:

- A dedicated Test ID or execution identifier.
- Links to the parent abstract case, requirement, or risk.
- Relevant version, environment, and configuration.
- Specific accounts, roles, and input data.
- Settable preconditions.
- Sufficiently clear execution steps.
- Specific expected results or rule-based calculations.
- Postconditions and data to inspect.
- Cleanup or state restoration methods.

For example:

| Field | Concrete Value |
| --- | --- |
| Test ID | TC-COUPON-014 |
| Abstract case | ATC-COUPON-01 |
| Environment | Staging, build 2.6.1 |
| Account | qa-customer-17, customer role |
| Cart | CART-TEST-481, eligible subtotal 600,000 VND |
| Promo code | SALE10, active, uses remaining |
| Other conditions | No max discount cap below 60,000 VND |
| Expected | Code accepted; discount 60,000 VND; new total 540,000 VND before other fees |

Concrete cases help others reproduce the same conditions. If using mutable accounts, codes, or data, ensure they still exist and are in the right state at execution time.

## 4. Comparing the Two Levels

| Aspect | Abstract Case | Concrete Case |
| --- | --- | --- |
| Purpose | Describe behavior and rules to test | Execute one case with specific data |
| Data | Value ranges, partitions, conditions, variables | Specific values, IDs, accounts, states |
| Preconditions | General constraints | Settable states in an environment |
| Expected result | Rules or relations that must hold | Projected values or states for chosen data |
| Direct executability | May need further concretization | Usually detailed enough to run |
| Reusability | High; can generate many cases | Dependent on specific data and environment |
| Traceability | Links requirements and test conditions | Links abstract cases, runs, and defects |
| Data volatility | Usually less affected by IDs or fixtures | May need updates when data expires or environment changes |

One abstract case can yield multiple concrete cases. For example, the same promo code rule can be concretized for valid code, expired code, non-existent code, order below threshold, and order at threshold. Each concrete case tests a defined set of conditions.

## 5. Relationship Between Requirements, Abstract Cases, and Concrete Cases

A design chain often looks like:

1. **Requirement:** specifies behavior or rules.
2. **Test condition:** decomposes requirements into verifiable aspects.
3. **Abstract test case:** describes scenario and general data constraints.
4. **Concrete test case:** assigns values, accounts, states, and environment.
5. **Test run:** executes the concrete case on a build and records results.
6. **Defect or verdict:** links deviations, evidence, and decisions.

~~~mermaid
flowchart TD
    R[Requirement / business rule] --> C[Test condition]
    C --> A[Abstract test case]
    A --> D1[Concrete case 1]
    A --> D2[Concrete case 2]
    A --> D3[Concrete case 3]
    D1 --> X1[Run and evidence]
    D2 --> X2[Run and evidence]
    D3 --> X3[Run and evidence]
    X1 --> F[Verdict / defect]
    X2 --> F
    X3 --> F
~~~

Relationships are not always one-to-one:

- One requirement can yield multiple conditions and multiple abstract cases.
- One abstract case can yield multiple concrete cases.
- One concrete case can run multiple times across different builds or environments.
- One failure can relate to multiple requirements or test cases.

Keep links via stable IDs so when requirements change, the team knows which cases to review; when a run fails, the team can trace back to the relevant rules and scope.

## 6. Example Transition from Abstract to Concrete: Promo Codes

Suppose confirmed policy states:

- Code SALE10 discounts 10% on eligible item value.
- Order must have eligible value of 500,000 VND or higher.
- Code must be valid and within usage limits.
- Maximum discount is 80,000 VND.
- Cannot be combined with other codes.

This is a study example. In real projects, calculation formulas, taxes, fees, excluded products, rounding rules, and usage-check timing must come from approved policy.

### 6.1. Abstract Case ATC-COUPON-01

**Objective:** verify a valid promo code is accepted and the discount amount is calculated accurately.

**Basis:** SALE10 promo rules stated above.

**Preconditions:**

- Customer is logged in.
- Cart contains at least one eligible product.
- Total eligible value is greater than or equal to minimum threshold.
- Code is within validity period and has remaining uses.
- No other code is currently applied.

**Abstract data:**

- `eligible_subtotal >= 500000`.
- `coupon_status = active`.
- `remaining_uses > 0`.
- `other_coupon_applied = false`.

**Steps:**

1. Open eligible cart.
2. Enter code SALE10.
3. Select Apply.
4. Observe code info, discount amount, and total.

**Expected result:**

- System accepts code.
- Discount equals the smaller of 10% of eligible subtotal and 80,000 VND, per confirmed rounding rules.
- Total is updated accurately.
- Code is not applied repeatedly outside policy.

This case defines rules and data relationships, without assigning a specific cart or account.

### 6.2. Concretizing into Specific Cases

| Test ID | Eligible Value | Code State | Expected |
| --- | ---: | --- | --- |
| TC-COUPON-014 | 600,000 VND | Valid, uses remaining | Accept; discount 60,000 VND |
| TC-COUPON-015 | 499,999 VND | Valid, uses remaining | Reject due to threshold unmet |
| TC-COUPON-016 | 500,000 VND | Valid, uses remaining | Accept; discount 50,000 VND |
| TC-COUPON-017 | 1,000,000 VND | Valid, uses remaining | Accept; max discount 80,000 VND |
| TC-COUPON-018 | 600,000 VND | Expired | Reject; total unchanged |
| TC-COUPON-019 | 600,000 VND | Uses exhausted | Reject; total unchanged |
| TC-COUPON-020 | 600,000 VND | Valid, uses remaining, but another code applied | Reject or prompt to remove old code per policy |

These cases concretize distinct branches. They are not seven random data inputs; each case verifies a meaningful condition or boundary.

### 6.3. A Complete Concrete Case

~~~text
Test ID: TC-COUPON-014
Abstract ID: ATC-COUPON-01
Name: Apply SALE10 to eligible cart
Environment: Staging, build 2.6.1

Preconditions:
- Account qa-customer-17 is logged in.
- Cart CART-TEST-481 has eligible value 600,000 VND.
- Code SALE10 is active and has remaining uses.
- No other promo code is applied.

Data:
- Code: SALE10
- Discount rate: 10%
- Max discount limit: 80,000 VND
- Eligible value: 600,000 VND

Steps:
1. Open cart CART-TEST-481.
2. Enter SALE10.
3. Select Apply.
4. Read discount details and total amount.

Expected result:
- Code is accepted.
- Discount amount is 60,000 VND.
- Post-discount total is 540,000 VND before other fees.
- No duplicate applications created for the same action.

Postconditions:
- Cart data is in a defined state for cleanup or re-creation.
- Code usage count is recorded per policy.
~~~

A concrete case should use reproducible test data. If the code or cart changes state after the run, reset or create fresh fixtures before re-running.

## 7. How to Select Data When Concretizing

Abstract cases identify data ranges and relationships. When transitioning to concrete cases, pick values representative of the rules, not merely values easy to create.

### 7.1. Equivalence Partitioning

Divide data into groups processed under the same rules. For promo codes:

| Partition | General Condition | Concrete Example |
| --- | --- | --- |
| Valid | Code exists, valid, uses remaining, order eligible | SALE10 with 600,000 VND cart |
| Non-existent | Code unrecognized by system | UNKNOWN10 |
| Expired | Current time outside validity window | OLD10 expired the day before |
| Uses exhausted | Remaining uses equal 0 | LIMIT10 fully used |
| Below threshold | Eligible value less than threshold | 499,999 VND |
| Wrong products | Cart lacks eligible items | Cart holds only excluded category |

Each partition may need multiple cases if sub-conditions exist. One representative value does not guarantee all cases in the partition work, but provides purposeful design.

### 7.2. Boundary Values

If the condition is `eligible_subtotal >= 500000`, values near the boundary are critical:

| Value | Meaning | Expectation |
| ---: | --- | --- |
| 499,999 | Just below threshold | Ineligible |
| 500,000 | Exact threshold | Eligible |
| 500,001 | Just above threshold | Eligible |

Abstract cases should state the need to verify below, at, and above the threshold. Concrete cases assign the corresponding values and expected results.

### 7.3. Decision Tables

When behavior depends on multiple conditions, decision tables help identify combinations to concretize:

| Condition / Rule | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Code exists | Yes | Yes | Yes | No |
| Code is valid | Yes | No | Yes | — |
| Order meets threshold | Yes | — | No | — |
| Uses remaining | Yes | — | Yes | — |
| Apply code | Yes | No | No | No |

From each column, the team can create one or more concrete cases. If there are too many conditions, it is unnecessary to try every combination; prioritize high-risk combinations, significant interactions, or explicitly required scenarios.

### 7.4. Combining Data and Checking Relationships

Not all data is independent. For example:

- Effective start date must precede end date.
- Order quantity must be positive and not exceed stock.
- Account must belong to the right organization or role.
- Total amount must equal line sums after applying discount rules.
- Retry transaction ID must link to the same logical operation.

When concretizing, check both individual values and relationships between values. A dataset with valid individual fields that violates a rule in combination can still be negative data worth testing.

## 8. Expected Results at Both Levels

Expected results must retain their meaning when transitioning from abstract to concrete cases.

### 8.1. At the Abstract Level

Describe rules or properties:

- If code is valid and order is eligible, code is accepted.
- Discount amount does not exceed maximum cap.
- If code is invalid, total amount is not altered erroneously.
- One apply-code action does not yield multiple discounts on the same cart.

### 8.2. At the Concrete Level

Assign values and compute results:

- Eligible value: 600,000 VND.
- Discount rate: 10%.
- Max cap: 80,000 VND.
- Result: min(600000 × 10%, 80000) = 60000 VND.
- New total: 540,000 VND before other fees.

### 8.3. Oracles Must Be Independent

Do not call the feature under test to derive expected results and then compare it against itself. Use confirmed formulas, decision tables, business rules, or independent reference data. If the oracle is wrong, many concrete cases can PASS together despite software defects.

If outcomes depend on time, exchange rates, dynamic policies, or external data, record the source and reference timestamp. A concrete case needs to know which rule version calculated its expected result.

## 9. From Concrete Case to Test Run

Concrete cases describe executable conditions and steps. A **test execution (test run)** records a single execution of that case on a defined build, environment, and data state.

A concrete case can run multiple times:

| Test ID | Build | Environment | Run | Result |
| --- | --- | --- | --- | --- |
| TC-COUPON-014 | 2.6.1 | Staging A | RUN-101 | PASS |
| TC-COUPON-014 | 2.6.2 | Staging A | RUN-118 | PASS |
| TC-COUPON-014 | 2.6.2 | Staging B | RUN-123 | BLOCKED |

Do not create a new test case just for running on a new build. Keep the same Test ID when conditions and objectives remain unchanged; create a new execution record to distinguish each run's result. If data, objective, or conditions change significantly, update the case version or create a new case per team convention.

### 9.1. Run Statuses

- **PASS:** actual result matches expected result under executed conditions.
- **FAIL:** deviation observed against expected result.
- **BLOCKED:** cannot evaluate yet due to environment, data, permissions, or dependencies.
- **NOT RUN:** not yet executed.

Run status is not design status. A case can be design-valid while a specific run is BLOCKED due to environment. Do not change a case's design status to "invalid" just because one run was blocked.

## 10. Managing Data of Concrete Cases

### 10.1. Mutable Data

Some data has a lifecycle:

- Promo codes expire.
- Accounts get locked or change roles.
- Products change prices or go out of stock.
- Transactions get processed.
- Usage counts decrement after each run.
- One-time tokens or links.

If a concrete case relies on stateful data, provide ways to reset, seed, or recreate it. Otherwise, subsequent runs may no longer test the same condition.

### 10.2. Shared Data and Parallel Runs

Do not let multiple cases mutate the same cart, usage-limited code, or account if they can alter each other's outcomes. You can:

- Provision dedicated data per test.
- Use fixtures generating data per execution ID.
- Run state-dependent cases sequentially.
- Lock shared resources if supported by the system.
- Clean up data after running per procedure.

### 10.3. Sensitive Data

Prefer synthetic or anonymized data. Never record passwords, tokens, cookies, full payment details, or unnecessary personal data in test cases and logs. Concrete cases need enough information to reproduce while still obeying access permissions and data protection policies.

## 11. Organizing Test Suites with Abstract and Concrete Cases

A good test suite typically has both general descriptions and concrete datasets.

### 11.1. Suggested Structure

~~~text
Requirement: REQ-COUPON-01
  |
  +-- Condition: COND-COUPON-VALID
  |     |
  |     +-- Abstract case: ATC-COUPON-01
  |            |
  |            +-- Concrete case: TC-COUPON-014
  |            +-- Concrete case: TC-COUPON-016
  |            +-- Concrete case: TC-COUPON-017
  |
  +-- Condition: COND-COUPON-INVALID
        |
        +-- Abstract case: ATC-COUPON-02
               |
               +-- Concrete case: TC-COUPON-018
               +-- Concrete case: TC-COUPON-019
~~~

The example above shows a requirement split into conditions, and each condition described by an abstract case and concretized into executable datasets.

### 11.2. Avoiding Unnecessary Case Duplication

If multiple cases differ only by one value while testing the same rule, an abstract template with a parameterized data table can be used. However, still assign distinct identifiers to cases if they test different partitions or risks and require independent result reporting.

Do not lump cases with differing expected results into one data row where it is impossible to tell which case failed. Conversely, do not create hundreds of separate test IDs if one data-driven test can cleanly manage values and outcomes.

### 11.3. Versioning

When business rules change, review the abstract case first because it holds the shared logic. Then identify which concrete cases are affected:

- Does the data still fall into the right partition?
- Did the expected result change?
- Does the case still trace accurately to the requirement?
- Do fixtures need updating?
- Do historical results need keeping for comparison?

Do not silently edit an old case and lose the ability to interpret prior build results. Per project convention, store change history, revisions, or new IDs for distinct objectives.

## 12. Applying in Manual and Automated Testing

### 12.1. Manual Testing

Abstract cases help testers understand objectives and variants to explore. Checklists or test charters can describe general conditions. During execution, testers record concrete data, states, environments, and actual results in the execution record.

For example, a charter for applying a promo code below, at, and above the threshold is concretized with three carts valued at 499,999, 500,000, and 500,001 VND. The executor records cart IDs and results for each attempt.

### 12.2. Data-Driven Automated Testing

Abstract cases can become test templates or parameterized test functions. Each dataset creates one concrete execution.

~~~python
def test_shipping_fee(order_total, expected_fee):
    actual_fee = calculate_shipping_fee(order_total)
    assert actual_fee == expected_fee

test_data = [
    (499_999, 30_000),
    (500_000, 0),
    (500_001, 0),
]

for total, expected in test_data:
    test_shipping_fee(total, expected)
~~~

In the example, test logic is the template; each `(order_total, expected_fee)` pair is a concrete dataset. Frameworks can generate a separate test result per row to report precisely which case PASSED or FAILED.

### 12.3. When to Split Test IDs?

Create separate IDs when:

- The case tests a different partition or rule.
- The expected result differs and needs independent reporting.
- Risk or priority differs.
- Tracing a specific defect is needed.
- It may be selectively run standalone in a suite.

The same test template can be used when only structured data changes and the objective stays identical. Ensure the reporting system retains each dataset and its outcome.

### 12.4. Do Not Automate an Unclear Oracle

Before turning an abstract case into a script, confirm formulas and expected results. If rules remain vague, automation only repeats fast without making conclusions more accurate. Clarify requirements beforehand or flag unconfirmed assumptions.

## 13. Evaluating Coverage at Both Levels

Coverage evaluation needs to inspect both general conditions and executed concrete cases.

### 13.1. Abstract Case Coverage

Ask:

- Does every requirement or risk have corresponding abstract cases?
- Are positive, negative, and exception rules described?
- Are key partitions and boundary values included in design?
- Are any conditions or branches lacking test conditions?

### 13.2. Concrete Case Coverage

Ask:

- Have concrete cases representing each partition been created?
- Does the data genuinely satisfy the abstract conditions?
- On which builds and environments were cases executed?
- Which cases are PASS, FAIL, BLOCKED, or NOT RUN?
- Is any data duplicated, expired, or no longer reproducible?

### 13.3. Coverage Matrix Example

| Rule | Abstract Case | Concrete Case | Status | Gap |
| --- | --- | --- | --- | --- |
| Valid code, eligible order | ATC-COUPON-01 | TC-014, TC-016, TC-017 | PASS | Haven't tried multiple product categories |
| Order below threshold | ATC-COUPON-02 | TC-015 | PASS | Haven't checked threshold in other currencies |
| Expired code | ATC-COUPON-03 | TC-018 | PASS | Haven't checked exact day-rollover moment |
| Code uses exhausted | ATC-COUPON-04 | TC-019 | BLOCKED | Fixture cannot reset usage count |
| No stacking codes | ATC-COUPON-05 | TC-020 | NOT RUN | Lacking second promo code data |

The matrix distinguishes design gaps from data gaps or execution gaps. Do not count an abstract case as verified merely because it is written; equally, do not treat many concrete cases in the same partition as full coverage of all rules.

### 13.4. Risk-Based Prioritization

When resources are limited, prioritize concrete cases capable of detecting severe consequences:

- Wrong money, wrong transaction state, or duplicate records.
- Bypassed permission checks or out-of-scope data access.
- Boundary conditions that can alter business decisions.
- Common flows with defect history.
- Condition combinations with many dependencies.

Document reasons if a partition or concrete case was not executed. High test case counts do not by themselves prove high risk coverage.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Abstract case only says "test feature" | No clear behavior or rule | State conditions, actions, oracle, and postconditions |
| Concrete case lacks data or environment | Others cannot reproduce | Record values, IDs, versions, and initial state |
| Using one dataset for every partition | Misses branches or boundaries | Concretize representative data for each group |
| Writing expected results by guessing | May misjudge the product | Confirm oracle from requirements or independent rules |
| Abstract and concrete cases unlinked | Hard to trace and update when requirements change | Use IDs and linking matrices |
| Changing data without creating new execution record | Unknown which dataset produced the result | Log each run and data used |
| Lumping cases into one test without distinguishing results | Hard to pinpoint which variant failed | Split results by parameter or test ID |
| Keeping shared stateful data | Results depend on execution order | Isolate fixtures and clean up data |
| Counting only concrete cases | Coverage inflated by duplicate cases | Evaluate by requirements, rules, partitions, and risks |
| Editing old cases without keeping history | Loses ability to interpret prior results | Version and preserve historical links |

## 15. Templates for Designing Abstract and Concrete Cases

### 15.1. Abstract Case Template

~~~text
Abstract Test ID:
Name / objective:
Requirements and risks:
Actors / scope:
General preconditions:
Parameters and data domains:
Constraints between parameters:
Business-level steps:
Expected result / oracle:
Postconditions:
Partitions / branches to concretize:
~~~

### 15.2. Concrete Case Template

~~~text
Concrete Test ID:
Abstract Test ID:
Case name:
Build / environment / config:
Account / role:
Settable preconditions:
Concrete input data:
Execution steps:
Concrete expected result:
States and data to observe:
Postconditions / cleanup method:
Priority / evidence:
~~~

### 15.3. Execution Run Record Template

~~~text
Execution ID:
Concrete Test ID:
Date/time:
Build / environment:
Actual data used:
Executor person or worker:
Actual result:
PASS / FAIL / BLOCKED / NOT RUN:
Logs / screenshots / request ID / evidence links:
Related defects:
Notes on deviations from design:
~~~

These three templates separate design objective, execution data, and per-run results. They can be combined in a test management tool provided fields and links remain clearly stored.

## 16. Pre-Suite Inclusion Checklist

1. **Objective:** Does the abstract case describe a specific behavior or risk?
2. **Basis:** Is there a confirmed requirement or rule serving as oracle?
3. **Conditions:** Are preconditions and data constraints clear?
4. **Partitions:** Have valid, invalid, and critical boundary groups been considered?
5. **Concretization:** Does each concrete case have clear values, accounts, states, and environment?
6. **Expected result:** Can outcomes be calculated or observed independently?
7. **Traceability:** Are there links across requirements, abstract cases, concrete cases, and runs?
8. **Reproducibility:** Can data be recreated or reset?
9. **Isolation:** Do cases collide on data when running in parallel?
10. **Reporting:** Can you tell exactly which dataset PASSED, FAILED, or was BLOCKED?
11. **Maintenance:** When requirements change, can affected cases be identified?
12. **Risk:** Are unexecuted cases listed alongside reasons?

## 17. Self-Check Exercise

A system allows users to transfer money between two internal accounts. Assumed rules:

- Sender must be logged in and authorized to transact.
- Amount must be greater than 0 and not exceed available balance.
- Recipient account must exist and be active.
- Upon successful transfer, source account decreases and recipient account increases by the same amount.
- Resending the same request ID must not create a duplicate transaction.

Write one abstract test case for a successful money transfer, then concretize it into a case with specific data. Continue creating concrete cases for amount equals 0, amount exceeds balance, inactive recipient account, and resending the same request ID.

<details>
<summary>Suggested Answer</summary>

**Abstract case ATC-TRANSFER-01 — Valid money transfer**

- Preconditions: sender is authenticated and permitted to transact; source account has available balance greater than or equal to transfer amount; recipient account is active.
- Abstract data: `amount > 0`, `amount <= available_balance`, `recipient_status = active`, unique `request_id`.
- Action: submit money transfer request.
- Outcome: transaction is accepted; source balance decreases and recipient balance increases by the same amount; transaction has appropriate ID and status.

**Concrete case TC-TRANSFER-001**

- Source account: ACC-TEST-101, available balance 2,000,000 VND.
- Recipient account: ACC-TEST-202, active status, balance 500,000 VND.
- Amount: 300,000 VND.
- Request ID: REQ-TRANSFER-001.
- Expected: transaction succeeds; source balance becomes 1,700,000 VND; recipient balance becomes 800,000 VND; only one transaction exists for that request ID.

Negative cases need dedicated data to prove the system rejects properly and leaves balances unchanged. For retry, resend the same request ID and verify no second debit or credit occurs. These are distinct concrete cases designed from the same set of transfer rules.

</details>

## Key Takeaways

Abstract test cases describe behaviors, rules, and data constraints at a general level. Concrete test cases assign values, accounts, states, and environments so cases can be executed, reproduced, and evaluated. One abstract case can generate multiple concrete cases to cover partitions, boundary values, and risk branches. Keep links across requirements, abstract cases, concrete cases, and individual runs; use independent expected results; manage mutable data; and clearly report what ran, what did not, and the limitations of the evidence.
