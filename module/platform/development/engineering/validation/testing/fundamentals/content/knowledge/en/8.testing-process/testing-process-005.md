# Designing Test Cases and Determining Expected Results

A test case is only valuable when the person running it knows **which condition to test, which data to use, what actions to take, and what result counts as correct**. Writing only "enter promo code and check" lets each tester try a different cart, interpret outcomes differently, and leaves evidence incomparable. If expected results are copied from the software under test, a product defect can get baked into the test and produce a false pass.

Test case design transforms requirements, risks, and test conditions into executable, repeatable, and evaluable cases. **Determining expected results** means defining upfront the outputs, states, and behaviors to observe based on reliable sources such as approved requirements, business rules, API contracts, or independent calculations.

This lesson belongs to the **Testing Process** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. Learners progress from analyzing the test basis to designing data, selecting techniques, identifying oracles, writing test cases, recording results, and evaluating risk-based coverage.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish test basis, test condition, test scenario, test case, test procedure, test data, and test oracle.
2. Identify the fields required in a test case so others can execute and reproduce it.
3. Choose reliable sources to determine expected results, including outputs, states, and side effects.
4. Apply equivalence partitioning, boundary value analysis, decision tables, state transitions, use-case flows, and combinatorial techniques.
5. Design representative data, boundary data, invalid data, and precondition states.
6. Distinguish pass, fail, blocked, and not run results; capture investigable evidence.
7. Evaluate test cases for clarity, independence, repeatability, traceability, and risk reduction.

## 2. Foundational Concepts

These terms are related but cannot be used interchangeably:

| Term | Meaning | Example |
|---|---|---|
| **Test basis** | Documents/information serving as the basis for test design | `SAVE10` requirement, API contract, business rules |
| **Test condition** | A testable aspect or property | Do not apply discount to shipping fee |
| **Test scenario** | A high-level situation or user flow | Customer applies a valid promo code to cart and views total |
| **Test case** | Specific set of preconditions, data, actions, and expected results | Cart 800,000 VND, shipping 30,000 VND, active `SAVE10`; expected total 750,000 VND |
| **Test data** | Values used to set up and execute the test case | `800000`, `30000`, `SAVE10` |
| **Test procedure / script** | Sequence of steps to execute one or more test cases | Create cart, apply code, call quote API, save response |
| **Test oracle** | Source/method for determining the expected result | Approved formula, independent reference table |
| **Expected result** | Outcome that must be observed if the system meets criteria | `discount=80000` VND, `total=750000` VND |
| **Actual result** | Outcome actually observed during execution | API returns `discount=83000`, `total=747000` |
| **Test result / status** | Verdict of an execution run | `PASS`, `FAIL`, `BLOCKED`, `NOT RUN` |

One **test scenario** can be implemented with multiple test cases. For example, the "apply promo code" scenario covers valid, expired, ineligible, near-cap, zero-shipping, and duplicate-request cases. A test case can run manually or via an automated script; the execution method does not alter the basis of expected results.

### 2.1. Where Does the Test Basis Come From?

The test basis must have an identifiable source and version. Depending on the project, it may include:

- Approved functional and non-functional requirements.
- Acceptance criteria, user stories, and business rules.
- API contracts, schemas, integration protocols, and UI specs.
- Designs, state diagrams, data models, and architecture.
- Applicable internal standards, contracts, security policies, or legal regulations.
- Operational data, past incidents, user feedback, and risk analysis.

If the test basis is missing, contradictory, or unapproved, log clarification questions. Do not turn a tester's assumptions into product policy.

### 2.2. What Does a Test Case Answer?

A good test case answers:

1. **Why run it?** Which requirement or risk needs evidence?
2. **What is tested?** Which specific behavior/condition?
3. **Where does it start?** Version, environment, and initial state?
4. **What does it use?** Data, accounts, permissions, and dependencies?
5. **How is it run?** Concrete steps or requests?
6. **What is expected?** Which outputs, states, side effects, and messages?
7. **What evidence is kept?** Logs, responses, screenshots, transaction IDs, or measurements?

If someone else cannot execute it again without asking about critical details, the test case lacks sufficient detail.

## 3. Structure of a Test Case

No single template fits every organization, but a test case commonly includes:

| Field | Purpose | Illustrative Content |
|---|---|---|
| **Test ID** | Stable identifier | `TC-PRICE-001` |
| **Title** | Brief description of what to verify | Verify `SAVE10` does not discount shipping fee |
| **Requirement / Risk ID** | Trace to test basis | `REQ-PRICE-01`, `RISK-PRICE-02` |
| **Objective** | State goal | Detect wrong discount calculation base |
| **Priority** | Risk-based ordering | High |
| **Preconditions** | State required before running | Valid cart, active promo code, no other promotions |
| **Environment / build** | Technical context | Build 2.4.1, staging, API contract v3 |
| **Test data** | Specific values | Item amount 800,000 VND, shipping 30,000 VND |
| **Steps / actions** | Operations or requests | Apply `SAVE10` and fetch quote |
| **Expected result** | Outcome required to pass | Discount 80,000 VND, total 750,000 VND |
| **Postconditions / cleanup** | Post-run state and data cleanup | No payment transaction created; delete test cart if needed |
| **Evidence** | Proof to retain | Request/response, timestamp, logs with sensitive data masked |
| **Execution result** | Outcome of a specific run | Actual, PASS/FAIL/BLOCKED, runner, timestamp |

**Test case design** and **execution results** should be kept separate. A test case is a reusable test asset; each run has its own build, environment, actual result, and status. Do not overwrite prior run results when history is needed.

### 3.1. Preconditions and Postconditions

**Precondition** describes the required state before execution. Example: active account, specific product in cart, unexpired promo code. If preconditions are wrong, the test outcome may lose meaning.

**Postcondition** describes the state after the action. Example: order in "pending payment" state, balance untouched, promo code not marked used when quoting fails. Postconditions are especially vital for write operations, transactions, retries, and authorization testing.

Never use preconditions to "pre-bake" the result the test is supposed to prove. For instance, if the goal is verifying an account can only use a code once, do not set a precondition that the code is already flagged used before testing and conclude rejection works. Establish the state following the actual scenario.

### 3.2. One Step Can Have Multiple Expected Results

Expected results are not just text on a screen. An action may require verifying:

- API response and HTTP status.
- Data fields, types, units, and values.
- Persisted state in the database.
- Number of records/transactions created.
- Displayed messages or content.
- Access permissions post-action.
- Emitted logs/audit events or messages.
- Absence of unintended side effects (e.g., no charge when payment is declined).

Seeing "Success" in the UI alone does not prove the transaction was persisted properly. Conversely, querying the database directly does not replace evaluating UX when requirements specify displayed content.

## 4. Determining Expected Results and Test Oracles

**Expected result** is the anticipated outcome for a specific condition. **Test oracle** is the source or method used to determine that result. This is the single most critical part for objective conclusions.

### 4.1. Common Oracle Sources

| Source | When Appropriate | Notes |
|---|---|---|
| Approved requirements / acceptance criteria | Business behavior is clearly specified | Must match effective version and scope |
| API contract / schema | Structure, data types, status, and API errors | Contracts don't always describe full business side effects |
| Business rules / independent formulas | Pricing, taxes, limits, allocations | Verify units, rounding, order of operations, and assumptions |
| Reference tables / golden data | Cross-checking catalogs or standard outputs | Must know source and update timestamp |
| Invariants | Conditions that must always hold in domain | E.g., sold seats never exceed available seats |
| State models | Checking valid/invalid state transitions | Model must be confirmed |
| Domain experts / authorities | Complex rules needing business interpretation | Record the decision and confirming owner |
| Reference system | Comparing behavior against a standard system | Must verify the reference system is actually reliable |

No oracle is universal across all test types. For usability, expected results may be task criteria and user observations; for performance, measurement thresholds under load; for security, permission matrices and denial behaviors.

### 4.2. Calculating Expected Results Independently of the Product

Suppose the `SAVE10` specification is:

- 10% off item subtotal, excluding shipping fee.
- Maximum discount 100,000 VND.
- Fractional amounts rounded down to whole VND.
- Shipping fee added after discount.

Independent oracle calculation:

~~~text
discount = min(floor(item_amount * 10 / 100), 100000)
total    = item_amount - discount + shipping_fee
~~~

With item subtotal 800,000 VND and shipping 30,000 VND:

- Discount = 80,000 VND.
- Total due = 800,000 − 80,000 + 30,000 = **750,000 VND**.

If the software returns 747,000 VND, do not accept 747,000 VND as expected merely because "that's what it outputs now." Verify against approved rules and check data, environment, and version.

### 4.3. Avoiding Weak or Self-Referential Oracles

Common pitfalls causing false conclusions:

- **Taking actual as expected:** the test merely echoes the behavior under test and catches no defects.
- **Copying product logic into tests:** product code and test code may share the exact same formula bug.
- **Relying on gut feel:** "UI looks fine" is not sufficient if requirements mandate measurable usability.
- **Comparing against unverified legacy data:** reference tables may be outdated.
- **Omitting tolerance:** performance measurements or floating-point math can vary; criteria must state tolerances and rounding rules.
- **Ignoring state:** a valid response that saves corrupt state or fires unintended transactions is still a deviation.

When a single exact value cannot be known, use **approved invariants, output relationships, metamorphic relations, or tolerances**. Clearly state what is acceptable and why.

### 4.4. Non-Deterministic Outcomes

Some features involve randomness, real-time inputs, external data, or approximate algorithms. Expected results can then be:

- An acceptable value range.
- A condition/invariant that must always hold.
- A statistical distribution or threshold over sufficiently many runs.
- An allowed terminal state among defined branches.
- External-service outcomes controlled via stubs/sandboxes and contracts.

For example, search suggestions may reorder equally scored results; requirements might only mandate relevant results appear in the top N. Do not force a rigid ordering if the spec doesn't require one.

## 5. Test Case Design Workflow

An eight-step workflow can be applied:

### Step 1 – Identify Test Basis and Version

Gather requirements, acceptance criteria, contracts, designs, business rules, and risk info. Record IDs, versions, approval status, and open questions. Never design expected results from outdated docs.

### Step 2 – Define Objectives and Test Conditions

Ask what must be proven and which consequences must be prevented/detected. Break broad requirements into conditions like "shipping fee excluded from discount," "cap not exceeded," "expired code rejected."

### Step 3 – Analyze Conditions, States, and Data

Identify equivalence classes, boundaries, condition combinations, before/after states, roles, and dependencies. For complex rules, use decision tables or state transition models.

### Step 4 – Select Techniques and Levels

Pick techniques likely to expose target defects; decide whether to test at unit/component, integration, system, or acceptance levels. Consider static/dynamic and functional/non-functional testing.

### Step 5 – Determine Oracles and Expected Results

Anchor expected results to authoritative sources or independent calculations. State units, tolerances, states, messages, and side effects. If unclear, log an open question.

### Step 6 – Prepare Test Data and Environments

Create representative and boundary data, accounts/permissions, configurations, dependent service versions, and initial states. Ensure data can be reset or isolated.

### Step 7 – Write and Review Test Cases

Write ID, objective, preconditions, steps, data, expected results, postconditions, evidence, and requirement/risk links. Review for clarity, repeatability, independence, and coverage.

### Step 8 – Execute, Record Results, and Refine

Record actuals, PASS/FAIL/BLOCKED/NOT RUN, defects, and evidence. When discrepancies or requirement changes arise, update test cases, data, oracles, and traceability.

## 6. Test Case Design Techniques

No single technique fits every problem. Combine techniques below based on requirement structure and risk.

### 6.1. Equivalence Partitioning

Group inputs expected to be treated similarly. Pick one or a few representatives from each group.

For example, a system accepts integer item quantities from **1 to 99**:

| Class | Representative Example | Expected |
|---|---:|---|
| Below limit | 0 | Reject |
| Within valid range | 10 | Accept |
| Above limit | 100 | Reject |
| Wrong type | `"mười"` | Reject per contract |
| Missing / null | `null` or omitted field | Handle per approved required/optional rule |

Partitioning cuts test counts while still probing distinct behavior groups. Never assume all values in a class are truly equivalent if other rules (e.g., permissions, states, special codes) alter behavior.

### 6.2. Boundary Value Analysis

Defects often occur at boundaries due to mistaken `>`, `>=`, `<=`, rounding, or limits. For 1–99, useful values include **0, 1, 2, 98, 99, 100**.

With a 100,000 VND discount cap and 10% rate, the subtotal threshold is 1,000,000 VND:

| Item Subtotal | 10% Before Cap | Expected Discount |
|---:|---:|---:|
| 999,999 VND | 99,999.9 VND | 99,999 VND if rounded down |
| 1,000,000 VND | 100,000 VND | 100,000 VND |
| 1,000,001 VND | 100,000.1 VND | 100,000 VND due to cap |

Depending on method, pick two values around the boundary or include values just inside/outside. Specs must clarify rounding and units before locking expected results.

### 6.3. Decision Table Testing

When outcomes depend on multiple combined conditions, map a condition–action table to avoid missing combinations.

Example: a promo code applies only when valid, cart is eligible, and redemptions remain:

| Rule | Valid Code | Eligible Cart | Uses Remaining | Action |
|---|---|---|---|---|
| D1 | Yes | Yes | Yes | Apply code |
| D2 | No | Yes | Yes | Reject code |
| D3 | Yes | No | Yes | Do not apply to cart |
| D4 | Yes | Yes | No | Reject due to exhausted uses |

The table illustrates a rule set. If multiple conditions fail together, clarify message precedence or handling in the spec. With many binary conditions, combinations explode; select combinations by risk or suitable reduction techniques without dropping mandatory conditions.

### 6.4. State Transition Testing

When behavior depends on current state and history, test valid states, valid transitions, and forbidden transitions.

Order example:

~~~text
NEW -> PENDING_PAYMENT -> PAID -> FULFILLING -> SHIPPED -> COMPLETED
  |             |
  +-> CANCELLED +-> CANCELLED (if policy allows)
~~~

Test conditions:

- New orders can move to pending payment.
- Successful payment moves to `PAID`.
- Shipped orders cannot revert to `NEW`.
- Duplicate payment callbacks do not create extra records.
- Order cancellation is allowed only in specified states and timeframes.

Test both valid and invalid transitions. State diagrams must be confirmed with the business owner; never infer all transitions solely from state names.

### 6.5. Use Case / Scenario-Based Testing

Tests meaningful user interaction flows including main flows, alternative branches, and exceptions.

"Purchase" example:

1. Customer logs in with a valid cart.
2. Selects shipping address.
3. Applies promo code.
4. Chooses payment method.
5. Confirms order and receives result.

Branches to consider: expired code, unserviceable address, declined payment, timeout after gateway processes payment, customer double-clicking submit. Scenarios preserve user context, while test cases concretize data and expected results per branch.

### 6.6. Combinatorial Testing (Pairwise / Combinatorial)

When many parameters combine (browser, OS, payment method, account tier, language), testing every combination is too costly. Pairwise selects a subset where every pair of values from any two parameters appears at least once.

Example parameters:

- Browser: Chrome, Firefox, Safari.
- OS: Windows, macOS, iOS.
- Payment: card, wallet.

Pairwise reduces test counts, yet **does not guarantee** finding bugs triggered only when three or more conditions interact. For high risks, test explicit combinations or higher interaction strengths.

### 6.7. Experience-Based and Exploratory Testing

Testers apply domain knowledge, historical defects, and unusual behaviors to form hypotheses:

- Double-clicking buttons or refreshing during payment.
- Dropping network right after sending a request.
- Entering Unicode characters, whitespace, or very long inputs.
- Changing permissions or state between two steps.
- Opening two tabs to edit the same record simultaneously.

Exploratory testing does not mean ad-hoc work. Use a **session charter** (mission, scope, timebox), log tried steps, data, observations, hypotheses, and findings so issues stay reproducible.

### 6.8. Metamorphic Testing When Single Oracles Are Hard

Some problems resist predicting exact outputs for every input. You can test relationships across runs (metamorphic relations).

For example, if the spec says adding a non-discounted item to a cart must not decrease the current total, check the relation between quotes before/after the change. Or when sorting ascending, every later item must be greater than or equal to the preceding one.

These relations must derive from confirmed requirements or domain properties. Never treat intuition alone as an invariant.

## 7. End-to-End Example: Designing Test Cases for `SAVE10`

Suppose the owner-approved test basis is:

**REQ-PRICE-01:** A valid `SAVE10` code gives 10% off item subtotal, excluding shipping fee; maximum discount is 100,000 VND; fractional amounts round down to whole VND; shipping fee is added after discount. If expired or invalid, discount equals 0.

### 7.1. Extracting Test Conditions

| Condition ID | What to Verify | Suggested Technique |
|---|---|---|
| C-01 | Valid code applies 10% to item subtotal | Main flow / partitioning |
| C-02 | Shipping fee is not discounted | Partitioning and distinguishing data |
| C-03 | Discount does not exceed 100,000 VND | Boundary values |
| C-04 | Fractional amounts round down | Boundary values |
| C-05 | Expired code is not applied | State / time transition |
| C-06 | Invalid code yields discount of 0 | Equivalence partitioning |

### 7.2. Independent Expected Result Calculation

~~~text
discount = min(floor(item_amount * 10 / 100), 100000)
total    = item_amount - discount + shipping_fee
~~~

Examples:

| Test Data | Expected Discount | Expected Total |
|---|---:|---:|
| Item 800,000 VND, shipping 30,000 VND, valid code | 80,000 VND | **750,000 VND** |
| Item 1,500,000 VND, shipping 30,000 VND, valid code | 100,000 VND | **1,430,000 VND** |
| Item 999,999 VND, shipping 1 VND, valid code | 99,999 VND | **900,001 VND** |
| Item 800,000 VND, shipping 30,000 VND, expired code | 0 VND | **830,000 VND** |
| Item 800,000 VND, shipping 0 VND, valid code | 80,000 VND | **720,000 VND** |

Note: using a **positive** shipping fee below the cap is essential to catch bugs that discount shipping too. Testing only zero shipping lets wrong and right formulas produce identical totals.

### 7.3. Detailed Test Case

| Field | Content |
|---|---|
| Test ID | `TC-PRICE-001` |
| Title | Verify `SAVE10` does not discount shipping fee |
| Requirement | `REQ-PRICE-01` |
| Condition | `C-01`, `C-02` |
| Priority | High |
| Preconditions | Cart exists; `SAVE10` active; no other codes/promotions; currency VND |
| Environment | Designated build on staging; quote API available |
| Data | `item_amount=800000`; `shipping_fee=30000`; `code=SAVE10` |
| Steps | 1. Create/prepare cart. 2. Send request to apply `SAVE10`. 3. Read quote response and cart state |
| Expected | `discount=80000`; `shipping_fee=30000`; `total=750000`; no payment transaction created |
| Cleanup | Delete test cart or reset to initial state |
| Evidence | Request/response, build ID, timestamp, related logs with sensitive data masked |

### 7.4. Additional Test Cases

| Test ID | Data / Condition | Expected | Condition |
|---|---|---|---|
| `TC-PRICE-002` | 1,500,000 VND, shipping 30,000 VND, valid code | Discount 100,000 VND; total 1,430,000 VND | `C-03` |
| `TC-PRICE-003` | 999,999 VND, shipping 1 VND, valid code | Discount 99,999 VND; total 900,001 VND | `C-04` |
| `TC-PRICE-004` | 800,000 VND, shipping 30,000 VND, expired code | Discount 0 VND; total 830,000 VND; response code per contract | `C-05` |
| `TC-PRICE-005` | 800,000 VND, shipping 0 VND, valid code | Discount 80,000 VND; total 720,000 VND | `C-01` |
| `TC-PRICE-006` | 800,000 VND, shipping 30,000 VND, nonexistent code | Discount 0 VND; business error per contract; no unintended state change | `C-06` |

These cases only cover the stated rule. If requirements include tax, stacking codes, negative amounts, refunds, concurrent code use, or usage limits, add corresponding test conditions.

## 8. Designing Test Cases for APIs and User Interfaces

A single requirement may need expected results across multiple layers:

| Layer | Example Check | Expected |
|---|---|---|
| Unit / component | Discount calculation function | Returns exact `discount` and `total` for chosen inputs |
| API | Send quote request | Status/schema/fields and values per contract |
| Integration | API calls promotion and order services | Data consistent across components |
| Database / state | Read order and promotion state | No payment created on quote; code consumed at rule-specified point |
| UI | Display price breakdown | Subtotal, discount, shipping, and total clear, matching response |
| End-to-end | Customer completes purchase | Order status, transaction, ticket/receipt consistent end-to-end |

Not every test case needs to inspect every layer. Pick observation points matching the goal and cost. For instance, unit tests don't check UI; end-to-end tests shouldn't verify every arithmetic branch because diagnosis becomes slow and noisy.

### 8.1. Verifying State and Side Effects

For an "apply code" action, expected results may include:

- Quote returns accurate amounts.
- Cart keeps items and quantities intact.
- Code is not marked used if rules consume codes only post-payment.
- No payment transaction is initiated.
- Required events/audits are emitted, if specified.

Asserting only the total can miss side-effect bugs like premature code consumption. Check the test basis to decide which states belong in scope.

## 9. Designing Test Data and Environments

### 9.1. Data Preparation Principles

Test data should be:

- **Representative:** reflects real data classes and usage patterns.
- **Purposeful:** every value tests a specific condition or risk.
- **Reproducible:** known generation source, initial state, and reset procedure.
- **Isolated:** prevents other tests from altering active data.
- **Safe:** exposes no personal data, secrets, or real payment credentials.
- **Rich in boundaries and exceptions:** includes small/large values, empty inputs, wrong types, expired items, and abnormal states.

Do not share one account across concurrent tests if account state changes. For idempotency or race-condition tests, use unique transaction IDs and dedicated data per run.

### 9.2. Test Data and Test Environments

Record:

1. Build/commit, configurations, and feature flags.
2. Environment (local, CI, integration, staging, production monitoring).
3. Required accounts, roles, and permissions.
4. Seed data, generated data, and cleanup/reset methods.
5. Dependent service versions, mock/stub/sandbox vs. real endpoints.
6. Clocks, timezones, devices, browsers, and network conditions when relevant.
7. Logs/traces/metrics and evidence storage.

Test cases running across different environments can differ due to configs, data, permissions, and dependencies. Never blame the product if the environment fails preconditions; record `BLOCKED` and investigate.

### 9.3. Using Simulated vs. Real Data

Mocks/stubs help test isolated components and simulate timeouts or rare responses. However, mocks do not prove real partner integrations work. Combine:

- Unit/component tests with simulated dependencies.
- Integration tests against sandbox services or integration environments.
- System/acceptance tests in representative environments.
- Post-release operational checks under authorized workflows.

When using real or production-like data, follow data protection, anonymization, and access policies. Never place tokens, passwords, card numbers, or raw personal data into test reports.

## 10. Reviewing Test Case Quality

Before execution, review test cases against these questions:

| Criterion | Review Question |
|---|---|
| Traceability | Are requirement/risk IDs and current test basis versions linked? |
| Clarity | Can someone else understand and run it without guessing? |
| Independent expected | Do expected results come from a trustworthy source, not copied actuals? |
| Focus | Does the case have a clear objective rather than mixing unrelated conditions? |
| Data | Does the data actually distinguish valid from invalid behavior? |
| Preconditions | Can initial states be set up and verified? |
| Postconditions | Are side effects checked and data cleaned up properly? |
| Repeatability | Are timing, randomness, state, and dependencies controlled? |
| Evidence | Are actuals, logs, responses, and environment context saved? |
| Risk | Does priority reflect the consequence of missing a defect? |

### 10.1. Avoid Oversized or Undersized Test Cases

- **Too large:** one case creates an account, orders, pays, refunds, changes password, and cancels. When it fails, diagnosing the breaking step is hard, setup is brittle, and dependencies multiply.
- **Too small:** splitting every trivial assertion into a standalone test case bloats the suite without testing meaningful behavior.

Set boundaries by **test objective, isolation level, reusability, and diagnosability**. One test case should target one primary objective; multiple related assertions supporting that objective are fine.

### 10.2. Independence and Execution Order

Test cases should be independent when possible: one test should not rely on leftover data from a previous test. When state dependency is inherent to a scenario, document the sequence and reset steps explicitly.

For example, a "single-use code" test needs two code applications or two sequential transactions. Write it as one sequential scenario, or two tests sharing a controlled fixture. Never depend on random runner ordering.

## 11. Executing and Classifying Results

After running, compare the **actual result** against expected under proper conditions:

- **PASS:** actual matches expected and required evidence is confirmed.
- **FAIL:** actual differs from expected, with confirmed discrepancy; log a defect or link an existing issue.
- **BLOCKED:** unable to run or conclude due to environment, permissions, data, dependencies, or unready test basis.
- **NOT RUN:** not yet executed.
- **SKIPPED / NOT APPLICABLE:** skipped with documented rationale per team workflow.

A test framework reporting failure does not automatically prove a product defect. The cause could be the test script, expected result, data, or environment. Triage before filing a defect.

### 11.1. Recording Actual Results Example

| Field | Content |
|---|---|
| Test ID | `TC-PRICE-001` |
| Build / environment | Build 2.4.1 / staging |
| Expected | `discount=80000`; `total=750000` |
| Actual | `discount=83000`; `total=747000` |
| Result | `FAIL` |
| Evidence | Request/response, timestamp, cart data, logs with sensitive info masked |
| Issue | May relate to discounting shipping fee; root cause needs verification |

Separate **what was observed** ("API returned 747,000 VND") from **hypotheses** ("formula may include shipping fee in discount base"). Do not assert a cause before inspecting code/data flows.

### 11.2. Confirmation Testing and Regression Testing

After fixing a defect:

- **Confirmation testing / re-testing:** re-run the test case that exposed the discrepancy to confirm the specific defect is fixed.
- **Regression testing:** run related cases to catch newly introduced defects or unintended side effects.

For example, fixing a discount formula requires re-running `TC-PRICE-001`, plus tests for caps, rounding, expired codes, zero shipping, and related total-amount integrations. Re-running only the single failed case is insufficient when changes touch shared branches.

## 12. Requirement and Risk Coverage

### 12.1. Bidirectional Traceability

A Requirements Traceability Matrix (RTM) links requirements to test conditions, test cases, results, and defects:

| Requirement | Condition | Test ID | Example Status |
|---|---|---|---|
| `REQ-PRICE-01` | Exclude shipping from discount | `TC-PRICE-001` | Not run |
| `REQ-PRICE-01` | Do not exceed cap | `TC-PRICE-002` | Not run |
| `REQ-PRICE-01` | Round down | `TC-PRICE-003` | Not run |
| `REQ-PRICE-01` | Expired code | `TC-PRICE-004` | Not run |

Forward traceability shows which cases test a requirement; backward traceability shows which requirements/risks a test or defect serves. Statuses in the table are design examples, not execution outcomes.

### 12.2. Do Not Just Count Test Cases

A requirement coverage metric might be defined as:

~~~text
Requirement coverage =
  requirements with at least one valid verification evidence
  / total requirements in scope * 100%
~~~

However, linking a test ID does not prove the test ran or passed. Also inspect:

- Condition/branch/state and boundary coverage.
- High-consequence risk coverage.
- Execution rate and pass/fail/blocked/not-run distribution.
- Open defects and known incidents.
- Areas lacking oracles or representative environments.

Code coverage helps spot unexecuted code, yet doesn't prove assertions are right or business requirements are covered. Similarly, **200 passing tests** mean little if they miss the primary risks.

### 12.3. Prioritize by Consequence

In payments, wrong totals, duplicate charges, data leaks, and lost orders usually carry far greater impact than minor layout flaws. When time is tight, prioritize tests delivering strong risk reduction while still honoring legal/contractual obligations and mandatory criteria.

There is no single coverage percentage or test count valid for every project. Reports should answer **what was tested, under what conditions, with what results, what risks remain, and who accepts those risks**.

## 13. Automation vs. Manual in Test Case Design

### 13.1. When to Automate

Suitable when:

- Tests repeat frequently (every commit, build, release).
- Expected results are clear, stable, and assertable.
- Data/environments can be set up and reset reliably.
- Checks matter for regression or span many data combinations.
- Long-term value outweighs build and maintenance cost.

Examples: pricing formula unit tests, API schemas, permission matrix checks, transaction state verification with controlled fixtures.

### 13.2. When Manual / Exploratory Testing Is Needed

Suitable when:

- Features are new and scenarios aren't fully known.
- Observing UX, message clarity, and interaction flow is needed.
- Expected results require human/expert evaluation.
- Data, environments, or dependencies are hard to stabilize.
- Testers need to form and adapt hypotheses during exploration.

Examples: whether new users understand displayed discounts, whether customers know a payment is pending vs. finalized, whether checkout confuses users on flaky networks.

### 13.3. Automation Cannot Fix a Weak Test Basis

If requirements are vague or oracles are wrong, automation just repeats ambiguity/errors faster. Before scripting, review test cases, expected results, data, and conditions. A stable automated test checking low-value risks still delivers limited value.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing only actions, omitting expected results | Unknown what constitutes a pass | Define oracles and expected results before running |
| Copying expected results from current actuals | Product bugs get treated as correct | Compute independently from approved basis |
| Testing only normal values | Misses boundary and state defects | Use partitioning, boundaries, decision tables, state transitions |
| Test cases lacking preconditions | Hard to repeat, unclear initial data | Document initial states and setup steps |
| Mixing unrelated objectives | Hard to diagnose failures | Split by objective; keep related assertions |
| Sharing data across tests | Order dependency and data races | Dedicated fixtures, resets, and isolation |
| Checking only the UI | Misses persisted state, APIs, and side effects | Choose observation points matching objectives |
| Assuming framework fail = product defect | Files invalid bug reports | Check oracle, script, data, and environment |
| Skipping regression after fixes | New defects may escape | Run impact analysis and select regression tests |
| Counting tests instead of assessing risks | Surface coverage missing major consequences | Trace tests to requirements/risks and report untested scope |

## 15. Practice Exercises

### Exercise 1 – Completing a Test Case

Requirement: "Users may change their password only after entering the correct current password."

Write a test case for an incorrect current password, including preconditions, data, steps, expected result, and postcondition.

**Suggested Answer:** Active account and authenticated user; submit wrong current password with valid new password; expected is API/UI rejection per contract, credentials unchanged, session/audit handled per policy. Do not log real passwords in test reports.

### Exercise 2 – Equivalence Partitioning and Boundary Values

A quantity field accepts only integers from 1 to 99. State the partitions and boundary values.

**Reference Answer:** Valid class 1–99; below 1; above 99; wrong type; missing/null. Boundary values can be 0, 1, 2, 98, 99, 100. Add numeric strings, floats, and booleans if the API might receive those types.

### Exercise 3 – Independent Expected Result

Promo code gives 10% off up to 100,000 VND on items; 30,000 VND shipping added after discount; round down. Calculate expected for 999,999 VND item subtotal.

**Answer:** 10% = 99,999.9 VND; rounded down is 99,999 VND; total = 999,999 − 99,999 + 30,000 = **930,000 VND**.

### Exercise 4 – Decision Table

Promo applies only if valid, cart eligible, and uses remain. List key combinations and expected actions.

**Hint:** One row with all conditions true applies the code; each remaining row has one false condition and rejects for that specific reason. If multiple fail simultaneously, ask the owner about message priority.

### Exercise 5 – Test Case or Test Scenario?

"Customer buys a train ticket from trip search to receiving the ticket" — is this a test case or a test scenario? What information is needed to make it executable?

**Answer:** It is a high-level flow scenario. It needs version/environment, account, train trip, seat, price, payment method, preconditions, detailed steps, and expected results at each state, including timeouts/exceptions if in scope.

### Exercise 6 – Classifying Results

A test expects API status 422 for invalid data, actual is 422, yet the test framework reports fail because the script reads the wrong status field.

**Answer:** No evidence of product failure; investigate the test script. After confirming actual matches contract and fixing the assertion, re-run. Log a test artifact defect if workflow requires.

## 16. Test Case Design Checklist

- [ ] Test basis matches approved version, source, and status.
- [ ] Objective, requirement/risk ID, and test condition clear.
- [ ] Preconditions, environment, accounts/permissions, and concrete data specified.
- [ ] Steps are repeatable without hidden assumptions.
- [ ] Expected results have reliable oracles independent of actuals, noting units/tolerances.
- [ ] Outputs, persisted states, messages, and relevant side effects verified.
- [ ] Representative, equivalence-class, boundary, state, and exception data included per risk.
- [ ] Cleanup/reset prevents order dependencies.
- [ ] Evidence and actual/result logging defined.
- [ ] Bidirectional traceability to requirements, risks, defects, and changes maintained.
- [ ] Reviewed for clarity, independence, repeatability, and maintenance cost.
- [ ] PASS, FAIL, BLOCKED, NOT RUN distinguished; unrun cases never counted as passing.

## 17. Key Takeaways

Test case design begins with **the test basis and risks**, translates into **test conditions**, selects techniques and data, determines **expected results using reliable oracles**, and documents reproducible steps and evidence. A good test case doesn't need to be long; it needs clear objectives, preconditions, data, actions, outcomes, and traceability.

Techniques like equivalence partitioning, boundary values, decision tables, state transitions, use cases, and pairwise help pick scenarios purposefully. No single technique guarantees zero defects. Combine static/dynamic testing, suitable levels, manual/automated approaches, and risk-based testing.

**Expected results must be defined beforehand with an independent basis.** During execution, record actuals and evidence; separate product defects from test/environment issues; after fixes, run confirmation and regression testing. Test results are only meaningful within the recorded scope, conditions, and data.
