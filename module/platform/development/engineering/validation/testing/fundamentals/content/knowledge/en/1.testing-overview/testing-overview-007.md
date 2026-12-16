# Relationships Among Requirements, Source Code, Testing, and Deliverables

> **The Testing Picture** — A lesson in module `VALIDATION_TESTING_FUNDAMENTALS`. The focus is connecting what users need, what the development team implements, what testing verifies, and what is actually delivered. This also forms the foundation for distinguishing `error`, `defect`, and `failure`; performing `verification` and `validation`; selecting test levels and types; designing test cases, data, and environments; and evaluating quality by risk.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of **requirements**, **acceptance criteria**, **source code**, **testing**, and **deliverables** within a single value-creation chain.
2. Trace bidirectionally from a requirement to implementing code, test cases, test results, and release versions; and trace backward from a defect or code change to the related requirement.
3. Design a test set with boundary data, exception conditions, and multiple levels instead of testing only one “happy-path” example.
4. Describe how to report defects, evaluate coverage by risk, and use test evidence for release decisions.

## 2. How Do the Four Components Connect?

A software product does not come together simply by writing code and running a few tests. The team must continuously cross-check **actual needs** against **described behavior**, **implemented behavior**, and **observed behavior**.

| Component | Core Question | Example Artifacts / Evidence |
| --- | --- | --- |
| **Requirement** | What problem must the system solve, for whom, and under what conditions? | User story, business rules, non-functional requirements, acceptance conditions |
| **Source code & config** | Where is that behavior implemented, and with what logic and dependencies? | Functions, APIs, UI, data schemas, configs, commits, pull requests |
| **Testing** | Does the implementation satisfy defined rules and user needs? | Test cases, test data, test scripts, results, logs, defects, risk reports |
| **Deliverable** | Which version is handed over or deployed, and how can it be operated and verified? | Build/container package, version, user guides, release notes, test results, deployment info |

The relationship is not strictly linear. **Requirements are the source for designing tests**, whereas **tests execute against source code or running products**. Test results may force the team to fix code, clarify requirements, or alter release decisions.

```mermaid
flowchart LR
    A["User needs"] --> B["Requirements & acceptance criteria"]
    B --> C["Design, source code & config"]
    B --> D["Test cases & test conditions"]
    C --> E["Build / runtime environment"]
    D --> F["Test execution"]
    E --> F
    F --> G["Evidence, defects & remaining risks"]
    G -->|Needs fix or clarification| B
    G -->|Needs code fix| C
    E --> H["Deliverable"]
    G -->|Quality decision| H
    H --> I["Real-world feedback"]
    I --> B
```

The diagram emphasizes two points:

- Having runnable code is **not enough** to claim a feature meets requirements.
- Having all tests “green” is **also not enough** to conclude the product fits needs, if requirements or test data are wrong, incomplete, or unrepresentative of reality.

### 2.1. Requirements Must Be Clear Enough to Verify

Consider the vague requirement: “The app must calculate a reasonable shipping fee.” The word “reasonable” allows developers, testers, and users to interpret it differently.

A verifiable version:

> For valid domestic orders, if the order subtotal **after discount** is **500,000 VND or more**, the standard shipping fee is **0 VND**; otherwise, the fee is **30,000 VND**.

Here, the team has defined scope (domestic orders), unit (VND), calculation point (after discount), threshold, comparison operator, and expected output. Testers can build tests for values just below, at, and just above the threshold.

**Acceptance criteria** should describe observable behavior without tying too tightly to how code is written. For example: “When subtotal after discount is 499,999 VND, displayed standard shipping fee is 30,000 VND.” The same criterion can be verified via API tests or UI tests.

### 2.2. Source Code Implements Rules, but Cannot Validate the Right Rule on Its Own

Code reviews and static analysis tools can catch many code issues; unit tests can confirm a function's output. However, if a developer misunderstands that the free-shipping threshold compares against the **pre-discount** subtotal, a cleanly structured function still implements the wrong business logic.

Thus, when evaluating quality, ask both questions simultaneously:

- **Verification — “Did we build it right per the spec?”** Example: does the code calculate fees matching the agreed acceptance criteria?
- **Validation — “Do the spec and product solve the right user need?”** Example: does the free-shipping policy match the business campaign users and product owners need?

Verification and validation complement each other. A build may pass every test based on an outdated spec yet fail to fit a new policy; or satisfy one user scenario while breaking another business rule.

## 3. Running Example: Calculating Shipping Fees

Suppose a team is building checkout for an online store. This is an **illustrative scenario**, not the specification of a live system.

### 3.1. Turning Needs into Identifiable Requirements

| ID | Requirement and Acceptance Criteria | Scope to Test |
| --- | --- | --- |
| **REQ-SHIP-01** | For valid domestic orders, take `subtotal_vnd - discount_vnd`. If result is **≥ 500,000**, standard fee is **0 VND**; otherwise **30,000 VND**. | Typical values, boundary values, discounts dropping total below threshold |
| **REQ-SHIP-02** | Both input amounts must be **non-negative integer VND** and `discount_vnd ≤ subtotal_vnd`. Invalid inputs must be rejected. | Negative values, discount exceeding subtotal, wrong data types |
| **REQ-SHIP-03** | Upon order confirmation, displayed shipping fee and saved order fee must match **the same pricing data at confirmation time**. | UI, API, storage layer, cart/discount updates |

Assigning stable IDs helps readers link a change to related tests and artifacts even when requirement wording evolves.

For `REQ-SHIP-03`, testers cannot just call the fee function: they must check display and order-placement flows, because bugs can arise from the UI and server using different values.

### 3.2. Illustrative Implementation Code

The Python example below expresses the **core logic** for `REQ-SHIP-01` and `REQ-SHIP-02`. Integers in VND avoid floating-point errors in threshold comparisons.

```python
# shipping.py
FREE_SHIPPING_THRESHOLD_VND = 500_000
STANDARD_SHIPPING_FEE_VND = 30_000


def calculate_shipping_fee(subtotal_vnd: int, discount_vnd: int) -> int:
    """Tính phí giao hàng tiêu chuẩn cho đơn nội địa hợp lệ."""
    if type(subtotal_vnd) is not int or type(discount_vnd) is not int:
        raise TypeError("Số tiền phải là số nguyên VND")

    if subtotal_vnd < 0 or discount_vnd < 0 or discount_vnd > subtotal_vnd:
        raise ValueError("Số tiền không hợp lệ")

    amount_after_discount = subtotal_vnd - discount_vnd
    if amount_after_discount >= FREE_SHIPPING_THRESHOLD_VND:
        return 0
    return STANDARD_SHIPPING_FEE_VND
```

This function intentionally only computes the fee: checking whether the order is **domestic**, verifying the cart contains items, and ensuring the fee persists consistently must be handled by the appropriate system components. Never infer that a unit test on this function proves the entire shipping requirement.

### 3.3. Designing Test Cases from Requirements

A test case must specify **inputs, preconditions, execution steps, expected result, and requirement link**. The table below focuses on cases for the fee function; “rejected” means the function raises the corresponding exception.

| Test ID | Requirement | `subtotal_vnd` | `discount_vnd` | Expected Result | Purpose |
| --- | --- | ---: | ---: | --- | --- |
| TC-01 | SHIP-01 | 500,000 | 0 | 0 VND | Exact threshold |
| TC-02 | SHIP-01 | 499,999 | 0 | 30,000 VND | Just below threshold |
| TC-03 | SHIP-01 | 500,001 | 0 | 0 VND | Just above threshold |
| TC-04 | SHIP-01 | 520,000 | 20,000 | 0 VND | Post-discount equals threshold |
| TC-05 | SHIP-01 | 520,000 | 20,001 | 30,000 VND | Discount pushes total below threshold |
| TC-06 | SHIP-02 | 100,000 | 100,001 | `ValueError` | Discount exceeds subtotal |
| TC-07 | SHIP-02 | -1 | 0 | `ValueError` | Negative subtotal |
| TC-08 | SHIP-02 | 100,000 | -1 | `ValueError` | Negative discount |
| TC-09 | SHIP-02 | `500000.0` | 0 | `TypeError` | Reject float type |

For instance, if the coder used `subtotal_vnd >= 500_000` instead of the **post-discount** amount, TC-05 catches the mismatch between actual (0 VND) and expected (30,000 VND). Tests containing only non-discounted orders would miss this bug.

A complete test case for TC-05 can be written as:

- **Preconditions:** standard shipping policy applies to domestic orders; pre-discount goods total is 520,000 VND; valid discount is 20,001 VND.
- **Execution steps:** call the fee function or submit equivalent data through the checkout API.
- **Expected result:** post-discount total is 499,999 VND; shipping fee is 30,000 VND.
- **Execution evidence:** save test ID, version ID, environment, pass/fail result, and relevant logs or API responses.

### 3.4. Automating Stable Logic

With `pytest`, the team can re-run boundary tests on every code change:

```python
# test_shipping.py
import pytest
from shipping import calculate_shipping_fee


@pytest.mark.parametrize(
    ("subtotal", "discount", "expected"),
    [
        (500_000, 0, 0),
        (499_999, 0, 30_000),
        (500_001, 0, 0),
        (520_000, 20_000, 0),
        (520_000, 20_001, 30_000),
    ],
    ids=["TC-01", "TC-02", "TC-03", "TC-04", "TC-05"],
)
def test_shipping_fee_at_boundaries(subtotal, discount, expected):
    assert calculate_shipping_fee(subtotal, discount) == expected


@pytest.mark.parametrize(
    ("subtotal", "discount", "error_type"),
    [
        (100_000, 100_001, ValueError),
        (-1, 0, ValueError),
        (100_000, -1, ValueError),
        (500_000.0, 0, TypeError),
    ],
    ids=["TC-06", "TC-07", "TC-08", "TC-09"],
)
def test_shipping_fee_rejects_invalid_inputs(subtotal, discount, error_type):
    with pytest.raises(error_type):
        calculate_shipping_fee(subtotal, discount)
```

The test code illustrates implementation and expected behavior; **it is not assumed to have been run** on a live system. When executed, CI logs must tie to a specific commit/build so results remain traceable.

For `REQ-SHIP-03`, add at minimum:

1. **IT-SHIP-01 (integration):** create an order via API with a known cart and discount; verify both returned fee and persisted DB fee equal 30,000 VND when post-discount total is 499,999 VND.
2. **E2E-SHIP-01 (end-to-end):** on the checkout UI, apply discount, verify fee before confirming, complete order, and verify fee on the order detail page.
3. **IT-SHIP-02 (data-change scenario):** modify promo code or cart contents between relevant steps; verify the system recalculates or blocks confirmation per agreed rules, avoiding stale fee persistence.

These tests require an API environment, database, test accounts, carts, promo codes, and data state control. They cost more to run and maintain than unit tests, yet catch cross-layer wiring defects that unit tests miss.

## 4. Traceability: Requirements ↔ Code ↔ Testing ↔ Delivery

**Traceability** is the ability to follow a requirement forward to related artifacts, and backward from an artifact to why it exists. Relationships are often **many-to-many**: one requirement may be implemented across multiple components and verified by multiple tests; one test may check multiple requirements.

### 4.1. Minimal Traceability Matrix

| Requirement | Expected Implementation | Test / Verification | Trace in Deliverable |
| --- | --- | --- | --- |
| REQ-SHIP-01 | `calculate_shipping_fee` function, fee policy config | TC-01 through TC-05 | Commit/build containing rule; unit test results tied to build |
| REQ-SHIP-02 | Function input validation, API request validation | TC-06 through TC-09; API validation tests | Invalid-input test results; agreed API error codes/responses |
| REQ-SHIP-03 | Order creation service, checkout API, order storage, and UI | IT-SHIP-01, IT-SHIP-02, E2E-SHIP-01 | Integration/E2E results, release notes, deployed version |

**Note:** the “expected implementation” and “trace” columns here are **illustrative designs**. In a real project, replace generic descriptions with traceable code paths, pull request IDs, test runs, commit hashes, or build IDs.

A useful matrix must support both directions:

- **Forward:** `REQ-SHIP-01 → fee calculation code → TC-01...TC-05 → test results → delivered build`. This proves a rule was implemented and checked.
- **Backward:** `Test TC-05 fails → fee calculation code → REQ-SHIP-01 → business owner`. This identifies what to fix and whose sign-off is needed.

If a test does not map to any requirement, it need not be deleted: it may cover regression, security, reliability, or an undocumented requirement. The team should explain its value and link it to the relevant risk or quality policy.

### 4.2. Common Traceability Gaps

| Symptom | Risk | Action to Take |
| --- | --- | --- |
| Requirement has code but no tests | Bugs slip through when modifying the feature | Design tests per acceptance criteria and risk level |
| Tests exist without identifiable requirement or risk | Hard to maintain, unclear impact when requirements change | Add test IDs, purpose, and expectations |
| Tests passed on an old commit, release uses a newer commit | No direct evidence for the actual deliverable | Run appropriate checks on the exact artifact/commit to release |
| UI is right yet persisted data is wrong | Inconsistency affecting orders and reconciliation | Add integration tests and check persisted data |
| Requirement changed while tests kept old expectations | Tests validate outdated rules | Update requirements, code, and tests in sync |

You do not have to build manual spreadsheets for every line of code. Links can live in requirement trackers, test tags, pull requests, and pipelines. What matters is **being able to trace rationale, blast radius, and evidence** when needed.

## 5. Testing as a Feedback Loop Between Requirements and Code

### 5.1. Distinguishing Error, Defect, and Failure

These three concepts describe distinct links:

| Concept | Meaning | Shipping Feature Example |
| --- | --- | --- |
| **Error (human mistake)** | Mistake in understanding, designing, or coding | Developer mistakenly believes threshold applies before discounts |
| **Defect / bug** | Flaw residing in requirements, design, code, or other artifacts | Conditional uses `subtotal_vnd` instead of post-discount amount |
| **Failure (incident/wrong runtime behavior)** | System shows output differing from expectations under concrete run conditions | With 520,000 VND and 20,001 VND discount, system displays 0 VND instead of 30,000 VND |

A defect does not always cause a failure on every run. Testing only non-discounted orders lets the discrepancy stay silent. That is why boundary data, interacting conditions, and risk analysis are needed.

### 5.2. From Test Failure to an Evidence-Backed Fix

Example defect ticket **DEFECT-SHIP-017 (hypothetical)**:

| Field | Content |
| --- | --- |
| Title | Free shipping applied wrongly when post-discount total is below 500,000 VND |
| Links | REQ-SHIP-01, TC-05 |
| Version / environment | Build under test, test environment, and fee policy configuration |
| Steps to reproduce | Create domestic order, subtotal 520,000 VND, discount 20,001 VND; open checkout |
| Expected result | Post-discount total 499,999 VND, shipping fee 30,000 VND |
| Actual result | Shipping fee 0 VND |
| Evidence | API response, UI screenshot/logs, test data, and run timestamp |
| Impact | Assess by business harm, user scope, and likelihood |

A sound resolution workflow is **reproduce → find root cause → fix code or clarify requirement → review → re-run failed test → run related regressions → record results on the exact build**. Never automatically “change the test to green” without confirming expectations against requirements.

## 6. Choosing Test Levels and Types by Risk Category

The same requirement may require multiple checking methods, because each observes a different layer of the product.

| Level / Activity | Primary Objective | Shipping Fee Example |
| --- | --- | --- |
| **Static evaluation (review, static analysis)** | Find ambiguities, missing conditions, code issues without execution | Reviewing “after discount” formula, money data types, API rules |
| **Unit test** | Check small isolated logic units | TC-01 through TC-09 for the fee calculation function |
| **Integration test** | Check coordination across API, services, DB, and external components | Fee computed in API matches fee stored in order |
| **System / end-to-end test** | Check user flow on the integrated system | Add item → apply discount → checkout → view order |
| **Acceptance test / UAT** | Validate business rules and fitness for user needs | Business rep accepts policy, displayed details, and flow |

**Test types** describe attributes to evaluate: functional, performance, security, usability, compatibility, accessibility, resilience, etc. For example, the shipping fee might be **mathematically right** yet the API is too slow, or one user can access another user's order; unit tests on the fee calculation will not verify those risks.

**Regression testing** aims to verify existing behaviors still hold after changes; it can occur at multiple levels.

### 6.1. Manual and Automated Testing Support Each Other

- **Prioritize automation** for repetitive math, boundary data, and stable flows with deterministic verification. Unit tests for the fee function are a good fit.
- **Prioritize directed or exploratory manual testing** when evaluating user experience, error copy, ambiguous requirements, novel scenarios, or unmodeled risks.
- **Combine both** on critical business areas: automation runs regressions on every change; testers and business owners explore interaction scenarios and edge states.

Not everything needs automating. A test's value depends on **the risks it catches, reliability, maintenance cost, and feedback speed**, not simply whether it runs via script.

### 6.2. Data and Environment Are Part of the Evidence

For results to be repeatable, tests must state clearly:

1. **Data:** subtotal, discount, address type, account type, order status, and data constraints; include typical, boundary, invalid, and key combinations.
2. **Environment:** build/commit, free-shipping config, service versions, database, browser or device if relevant.
3. **Dependencies:** external APIs, data stores, system clock; use mocks/stubs to isolate unit tests, while maintaining integration checks with real dependencies or representative environments per risk level.
4. **Reproducibility:** how to seed and clean up data, avoid leftover-state dependencies, and protect sensitive info in test data.

A test that “passes on my machine” without knowing which build or data it ran against is weak evidence for release decisions.

## 7. From Test Results to Deliverable Decisions

A **deliverable** usually comprises runnable software (artifact, container, installer, or deployed release) alongside information to use, operate, and verify it. Test scripts and reports are **decision-support evidence**, not substitutes for the product.

A release process may use these gates:

| Gate | Question to Answer | Typical Evidence |
| --- | --- | --- |
| Before coding | Are requirements clear, with acceptance criteria and identified key risks? | Agreed requirements, data examples, reviews |
| Before merging code | Does the change follow rules, include relevant tests, and pass review? | Pull request, unit tests, static checks, reviews |
| Before release | Did critical flows run on the exact build, and how do open defects impact it? | Integration/E2E/UAT, defect list, traceability matrix |
| At handover | Do we know the exact build, configuration, and deploy/rollback steps? | Version/commit ID, release notes, deploy & rollback guides |
| Post-release | Does live behavior continue meeting needs? | Monitoring, user feedback, incidents, change requests |

A **release gate** can stipulate: all mandatory high-risk tests pass; open critical bugs are resolved or explicitly risk-accepted by an authorized owner; the tested artifact matches the artifact slated for delivery. Specific thresholds are project-determined—no single pass percentage suits every system.

### 7.1. Which Coverage Actually Matters?

The team should distinguish:

- **Requirement coverage:** how many in-scope requirements have linked tests or verification activities; also check execution results and scenario depth.
- **Code coverage:** how many lines/branches of code were executed by tests. This signals unreached areas; it **does not prove** assertions are right or requirements are right.
- **Risk coverage:** how thoroughly high-impact, likely failure scenarios have been checked, and which risks lack evidence.
- **Test pass rate:** percentage of passed runs out of executed runs in a specific set, environment, and version; does not measure scenarios never written as tests.

For example, 10/12 requirements having linked tests equals **83.3% coverage by requirement count**. If the 2 untested requirements involve billing and data access control, release risk may remain very high. Similarly, **95% code coverage** does not guarantee REQ-SHIP-03, because database persistence consistency might remain unchecked.

Instead of reporting a single number, summarize: **high-risk requirements and scenarios; tests run on which build; results; open defects; environment limits; decision and accountable owner**.

### 7.2. When a Requirement Changes, What Else Must Change?

Suppose the product owner raises the free-shipping threshold from **500,000 VND** to **600,000 VND**, keeping the 30,000 VND fee. A controlled change requires:

1. Updating the version of `REQ-SHIP-01` and acceptance criteria, clarifying effective date/conditions of the new policy.
2. Locating the threshold in config or code, plus all UI places displaying policy text.
3. Updating boundary test expectations to 599,999, 600,000, and 600,001 VND; adding tests for post-discount effect; updating integration/E2E if needed.
4. Re-running relevant tests on the build containing the change and recording results and remaining risks.
5. Updating documentation, release notes, and config/deploy details; verifying the delivered artifact matches test results.

Changing only the constant in code while keeping old tests and docs causes tests to fail even though code matches the new policy. Updating test expectations to make tests pass without product owner confirmation can accidentally legitimize a wrong change.

## 8. A Practical Cycle You Can Apply Right Away

For each small feature, use this cycle:

1. **Understand the need:** identify users, goals, scope, constraints, and risks.
2. **Write verifiable requirements:** assign IDs, acceptance criteria, positive/negative examples, and boundary cases.
3. **Design tests early:** pick tests by requirement and risk, specifying data, environment, level, and owner.
4. **Implement and review:** link issues/requirements to source code, pull requests, and config changes.
5. **Execute, log, fix:** save results by test ID and build; create defects with repro steps; run regressions post-fix.
6. **Verify before handover:** confirm critical requirements are verified, note unresolved risks, and prepare exact artifacts plus usage/deploy docs.
7. **Gather post-handover feedback:** use production bugs and user feedback to refine requirements, add regression tests, and improve the next cycle.

A handy mnemonic is asking four consecutive questions: **“What is needed?” → “What was built?” → “How is it proven?” → “Which exact version is delivered?”** If any verifiable answer is missing, the chain from requirement to product has a weak link.

## 9. Practice Exercises and Self-Check

### Exercise 1: Building a Traceability Matrix

Given a new requirement: “Domestic orders with post-discount total from 500,000 VND receive free standard shipping, while express shipping always charges a separate fee.”

Outline:

- Two separate requirement IDs for standard and express shipping.
- At least three boundary or combined cases.
- Code or config locations to inspect and two suitable test levels.
- Evidence to keep proving the release implemented both rules.

**Reference hint:** test a 500,000 VND order with standard shipping, a 499,999 VND order with standard shipping, and a 500,000 VND order with express shipping. Testing three amounts with only one shipping type misses interaction risks between **service type** and **fee threshold**.

### Exercise 2: Analyzing a Failure

In the test environment, an order has subtotal 520,000 VND, discount 20,001 VND, yet the API returns shipping fee 0 VND.

**Questions:** Is the wrong behavior a failure or a defect? What else is needed for a reproducible bug report? Which test in the table was designed to catch this?

**Reference answer:** the observed wrong result is a **failure**; investigating may reveal a **defect** such as comparing pre-discount subtotal. You need requirement ID, build, environment, data, repro steps, expected/actual results, and logs. **TC-05** is the matching unit test; add a corresponding API test if the bug occurs at the integration layer.

### Exercise 3: Release Decision

A team reports: “Unit tests are 100% passing, code coverage 96%,” yet has not checked whether the fee saved in the database matches the UI fee.

**Question:** Is there enough evidence to claim REQ-SHIP-03 passes?

**Answer:** **No.** Unit test metrics and code coverage do not directly prove consistency among UI, API, and stored data. Integration or end-to-end checks on the intended deliverable build are required, along with impact assessment if those checks cannot run.

---

## Knowledge Summary

**Requirements** define expected behavior and value; **source code** implements behavior; **testing** checks specs against execution results and evaluates fitness for user needs; **deliverables** are concrete versions backed by evidence, documentation, and operational info. A testing process adds value when it maintains **bidirectional traceability**, uses reproducible data and environments, picks test levels by **risk**, manages defects with evidence, and ties results to **the exact delivered version**.
