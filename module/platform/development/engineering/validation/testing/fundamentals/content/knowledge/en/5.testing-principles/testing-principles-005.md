# Why Test Suites Must Be Updated When Products and Understanding Change

## 1. A Once-Great Test Suite May No Longer Be Good Enough

Suppose a shopping-app team wrote 300 test cases, ran them automatically every day, and saw 100% pass for three months. During that period, the product added loyalty tiers, changed shipping fee calculation to use post-discount totals, and moved order processing to an asynchronous service. The test suite stayed green. Yet upon release, Gold members were charged the wrong shipping fee and several orders were created twice after network drops.

What happened? Not necessarily that the old tests were badly written. They may have **fit the old version and assumptions**, while lacking the new conditions: membership tier, post-discount total, retries, and concurrent processing. Repeating the same un-updated cases keeps yielding green reports while providing zero evidence for the newly introduced risks.

This is the practical meaning of **"tests wear out"**, often illustrated through the **pesticide paradox**: if you repeat the exact same set of tests over and over, their ability to detect *new types of defects* diminishes over time. We must review and adjust test cases, data, techniques, oracles, and scope as our understanding or the product evolves.

**That does not mean deleting old passing tests.** Stable tests with accurate oracles checking behaviors that still matter remain a valuable regression safety net. The point is to **keep what remains valid and proactively expand or fix what no longer fits**.

Within the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build foundations in error, defect, and failure; verification and validation; test levels and types; test cases, data, environments, automation, defect reporting, and risk-based coverage. This lesson in the **Testing Principles** chapter focuses on: *When must a test suite change, which parts need changing, and what evidence tells us the suite is still trustworthy?*

After this lesson, you can:

1. Explain why re-running old tests is insufficient to assure quality for a changed product.
2. Spot signals requiring test updates from requirements, code, architecture, data, environments, user behavior, and new defects.
3. Distinguish **valid expected-result updates**, **adding test cases**, **fixing broken test mechanics**, **retaining**, and **retiring** a test case.
4. Perform change impact analysis to prioritize tests by risk and build traceability tables.
5. Manage test data, environments, stability, and coverage of a regression suite.
6. Clearly report verified evidence, gaps, and residual risks upon release.

## 2. What Assumptions Does a Test Suite Actually Encode?

A **test suite** is a collection of test cases or procedures and related assets used to evaluate product behavior. Beyond automated statements, it encodes numerous assumptions:

| Component | What It Represents | Example of Becoming Outdated |
| --- | --- | --- |
| **Goal / risk** | Why this case exists and what consequence it guards against | Previously only worried about wrong fees; now also duplicate orders on retry. |
| **Requirement / test oracle** | Which behavior is considered correct | Free-shipping threshold now varies by membership tier. |
| **Data / partitions / boundaries** | Which values represent condition groups | Suite only uses Standard customers, no Gold customers. |
| **Preconditions / state** | What state the system and data start in | Orders have a new `PENDING_PAYMENT` state, while fixtures assume only `NEW`. |
| **Actions and flows** | Ordering, submission count, roles, execution paths | Users can click resend after a timeout. |
| **Observation points** | Which UI, API, DB, events, or logs are checked | API returns 200 while DB side effects are written twice. |
| **Environment** | Build, config, browser, OS, DB, integrations, load | Synchronous mock fails to simulate new queues and parallel workers. |
| **Tooling / test code** | Locators, libraries, runners, test API contracts | DOM changes break brittle locators or tests wait with fixed sleeps. |

When an assumption changes, some tests may **fail even when the product meets the new requirements**, others may **pass despite defects**, and others become **unrunnable**. Thus, a "green test suite" is meaningful only when we know **which version, requirements, data, and environment it was designed for**.

### 2.1. Why "Pass" Has Limits

A test case can be expressed as:

\[
\text{Result} = \operatorname{Compare}(
  \text{Actual}(x, s, e, v),\,
  \text{Expected}(x, s, r)
)
\]

Where:

- \(x\): inputs; \(s\): pre-test state.
- \(e\): environment and dependencies.
- \(v\): running product version.
- \(r\): rules/requirements acting as the **oracle**, i.e., the basis for determining the right result.

When \(r\), \(v\), \(s\), or \(e\) changes, an old test may no longer answer the right question. `Expected` could even have been wrong from the start because the team misunderstood a requirement. Therefore:

> **All executed tests PASSing** does not imply **all important product behaviors are correct**.

Coverage and pass rates must be interpreted within the defined scope. They are not the probability that the product has zero defects.

### 2.2. Related Testing Principles

| Principle / Insight | Implication for Maintaining a Test Suite |
| --- | --- |
| **Testing shows the presence of defects, not their absence** | Do not treat a streak of green builds as an absolute guarantee. |
| **Exhaustive testing is impossible** | Select and update cases by risk, rather than just increasing count. |
| **Early testing** | Revisit tests as soon as requirements or designs change, instead of waiting until post-release. |
| **Defect clustering** | Invest extra cases in high-churn or bug-prone areas without ignoring other risks. |
| **Tests wear out / pesticide paradox** | Review and add data, paths, states, and techniques to catch defects the old suite never targeted. |
| **Testing is context dependent** | Do not reuse an old web test suite as-is to certify mobile, high-load, or new API quality. |
| **Absence-of-errors fallacy** | If the product fails to solve real needs, spec-compliant tests remain insufficient for validation. |

Do not misread the "pesticide paradox" as a rule that old tests always become useless. A regression test enforcing an invariant like **never create two payment transactions** can remain crucial for years. What must be avoided is **relying solely on an unchanging set of conditions to evaluate a changed context**.

## 3. What Changes Trigger a Test Suite Review?

### 3.1. Business Requirements and Acceptance Criteria Change

For example: previously all customers got free shipping from 500,000 VND; now Gold members get free shipping from 400,000 VND, and the threshold uses the post-discount total. Related expected results must reflect the new rule **once confirmed**. Simultaneously, add Gold/Standard partitions, 400,000/500,000 boundaries, and voucher scenarios.

If a test still expects Gold at 400,000 VND to pay 30,000 VND, it will FAIL when the system implements the new requirement properly. Updating the oracle with justification is valid; altering expected values merely to make CI green while requirements are unclear is wrong.

### 3.2. Design or Architecture Changes Even When User Behavior Stays the Same

For example: a synchronous call becomes an event published to a queue. The criterion "do not create duplicate orders" stays unchanged, yet old tests checking only synchronous responses are no longer enough. Consider:

- Retries after a lost response.
- Duplicate, delayed, or out-of-order events.
- Two consumers processing the same event ID nearly simultaneously.
- DB consistency, recoverability, and completion latency.

This is a case where **the oracle does not necessarily change, but execution conditions and observation points must**.

### 3.3. Defects or Production Incidents Reveal New Understanding

An escaped defect may reveal a missing data partition, an unmodeled state path, a weak test oracle, or an unrepresentative environment. Turn that insight into regression tests or other suitable testing activities.

For example: the product fails only when an email contains Unicode characters and the account already exists under another normalization form. Add a normalization test case rather than merely fixing the broken record and waiting for the bug to return.

**Root-cause analysis** should inspect both the code defect and why the test suite missed it early: missing boundary case, missing data, missing side-effect checks, or missing requirement.

### 3.4. Users and Usage Contexts Change

The product expands to small-screen devices, weak-network regions, or new user demographics. A test suite designed for desktops and office Wi-Fi may not reflect real usability or performance. Revisit **validation**: can new users complete tasks under target conditions?

Even if APIs and business rules stay constant, device matrices, input methods, accessibility, languages, and response times must be re-evaluated.

### 3.5. Environments, Dependencies, and Operational Data Change

Upgrading DBs, browsers, OSes, libraries, vendor retry policies, feature flag configs, or shifting data distributions can alter behavior. Update compatibility matrices, test data, integration tests, API contracts, and reproduction setups.

A test suite running entirely on mocks remains useful for isolated logic, yet cannot substitute for contract and integration tests against real or sandboxed services when risks lie in inter-component communication.

### 3.6. The Test Suite Itself Develops Problems

Tests that are flaky, redundant, unusually slow, have brittle locators, or leak fixture data make reports untrustworthy. Test maintenance is necessary even when product functionality does not change. However, before labeling a test "flaky due to test code," rule out the possibility of a **non-deterministic product defect**.

## 4. Running Example: Shipping Fee Policy Change

Consider an e-commerce system. In version **V1**, the policy is straightforward:

1. Gross item total `gross` is a non-negative integer VND.
2. Every customer gets free shipping when `gross >= 500_000`.
3. Otherwise, the shipping fee is **30,000 VND**.
4. In V1, discount vouchers do not affect free-shipping eligibility.

Later, the business approves policy **V2**:

1. **Standard** members get free shipping when post-discount total `net >= 500_000`.
2. **Gold** members get free shipping when `net >= 400_000`.
3. `net = max(0, gross - discount)`, where `discount` is a valid non-negative voucher amount not exceeding `gross`.
4. Below the threshold, the fee remains **30,000 VND**.
5. Other assumptions such as delivery zones remain unchanged within the example scope.

The figures and tier names above **are purely learning assumptions**. In a real system, verify voucher rules, monetary calculation sources, taxes, currencies, delivery zones, and policy effective dates before writing oracles.

### 4.1. When V1 Passes, What Remains Unproven for V2?

| ID | Input Data | Expected in V1 | Expected in V2 | Test Disposition |
| --- | --- | ---: | ---: | --- |
| SH-01 | Standard, gross 499,999, discount 0 | 30,000 | 30,000 | **Keep** regression: below Standard threshold |
| SH-02 | Standard, gross 500,000, discount 0 | 0 | 0 | **Keep** regression: exact Standard boundary |
| SH-03 | Standard, gross 500,001, discount 0 | 0 | 0 | **Keep** regression: above boundary |
| SH-04 | Standard, gross 510,000, discount 20,000 | 0 | 30,000 | **Update oracle** to post-discount basis |
| SH-05 | Gold, gross 400,000, discount 0 | 30,000 | 0 | **Add/adjust** case for Gold at boundary |
| SH-06 | Gold, gross 399,999, discount 0 | 30,000 | 30,000 | **Add** case below Gold boundary |
| SH-07 | Gold, gross 410,000, discount 10,001 | 30,000 | 30,000 | **Add** discount pushing net = 399,999 |
| SH-08 | Gold, gross 410,000, discount 10,000 | 30,000 | 0 | **Add** discount making net = 400,000 |

Policy V1 in the table applies a single threshold to all customers; V2 introduces the Gold tier. Row SH-04 is especially instructive: **for identical inputs, the expected result validly changes because the requirement changed**. Meanwhile SH-01 through SH-03 stay valuable and should be retained.

If the team only ran old tests with `discount = 0`, most tests would still pass even if a developer forgot to switch the threshold calculation to **net**. This is a classic example of a **coverage gap** when the test suite does not evolve alongside requirements.

### 4.2. Revisit Both Partitions and Boundaries

With V2, the data space gains new dimensions:

| Dimension | Groups to Consider | Why It Matters |
| --- | --- | --- |
| Membership tier | Standard, Gold, unrecognized tier | Different thresholds; invalid tier must have clear handling |
| Net value | Just below, exact, just above each tier's threshold | Catch `>` vs `>=`, rounding, or unit bugs |
| Voucher | None, pulls net below boundary, hits boundary, exceeds cart value | Check post-discount rules and data validation |
| Voucher status | Valid, expired, ineligible | Must confirm which discount actually applies |
| Delivery zone | Supported zones and exceptions | Avoid claiming global free shipping if policy restricts zones |
| Configuration | Policy V1, V2, feature flags, and effective dates | Avoid testing against the wrong rule version |

There is no need to run every imaginable combination. Select **high-risk boundaries, partitions, and interactions**. With many independent dimensions, pairwise testing can help reduce combinations, though it does not replace dedicated tests for bugs requiring three or more simultaneous conditions.

### 4.3. Update Acceptance Criteria First, Then Modify Tests

Example BDD rules to align behavior:

~~~gherkin
Feature: Free shipping by membership tier and post-discount total
  As a customer
  I want to see the shipping fee calculated per the active policy
  So that I know my payment total before placing an order

  Scenario: Gold reaches exact threshold after voucher
    Given policy V2 is active
    And the customer has a valid Gold tier
    And the pre-discount item total is 410000 VND
    And a valid voucher discounts 10000 VND
    When the system calculates the shipping fee
    Then the evaluated post-discount total is 400000 VND
    And the shipping fee is 0 VND

  Scenario: Standard drops below threshold after discount
    Given policy V2 is active
    And the customer has Standard tier
    And the pre-discount item total is 510000 VND
    And a valid voucher discounts 20000 VND
    When the system calculates the shipping fee
    Then the evaluated post-discount total is 490000 VND
    And the shipping fee is 30000 VND
~~~

These scenarios serve both as shared understanding among business, developers, and testers, and as the basis for acceptance tests. They distinguish **justified expectation updates** from altering tests just to silence a failure.

### 4.4. Maintainable Data-Driven Test Pattern

With Python and pytest, V2 can be checked via a data table; `calculate_shipping_fee` is assumed to be the product function:

~~~python
import pytest
from shipping import calculate_shipping_fee

@pytest.mark.parametrize(
    "tier,gross,discount,expected_fee",
    [
        ("Standard", 499_999, 0, 30_000),
        ("Standard", 500_000, 0, 0),
        ("Standard", 500_001, 0, 0),
        ("Standard", 510_000, 20_000, 30_000),
        ("Gold", 399_999, 0, 30_000),
        ("Gold", 400_000, 0, 0),
        ("Gold", 410_000, 10_001, 30_000),
        ("Gold", 410_000, 10_000, 0),
    ],
)
def test_shipping_policy_v2(tier, gross, discount, expected_fee):
    actual = calculate_shipping_fee(
        tier=tier,
        gross_vnd=gross,
        discount_vnd=discount,
        policy_version="V2",
    )
    assert actual == expected_fee
~~~

This is an **illustrative example**, not a standalone runnable suite unless the project has a matching `shipping` module and function contract. Expected results come from the approved policy, avoiding copying the implementation's calculation logic and inadvertently making both code and oracle wrong together.

### 4.5. After Updating Expected Results, What Else Must Be Checked?

Real checkout scenarios also need **integration/system tests** to ensure fees match across the UI, order-creation API, invoice, and database. Add important variants:

1. Vouchers are applied or rejected accurately per rules.
2. Membership tier at fee calculation time comes from a trusted source, never trusting a client-tampered tier.
3. The fee displayed before clicking place order matches the actual persisted charge.
4. After retries or network failures, two orders or two payment records are not created for one order intent when uniqueness is required.
5. Regions, shipping types, or features not under V2 continue following their own approved rules.

Updating unit tests is necessary, yet **does not by itself prove** the entire checkout journey remains intact.

## 5. When Tests Fail After a Change, Do Not Rush to Patch Code or Tests

A new failure can have multiple causes:

| Symptom | Possible Hypothesis | Evidence to Check | Right Action |
| --- | --- | --- | --- |
| V1 test expects free shipping, V2 charges 30,000 | Valid rule change | Requirement and policy version, input data | Update oracle for V2 scope after confirmation |
| V2 Gold 400,000 gets charged 30,000 | Product defect, wrong tier, or V1 config still active | Trace `tier`, net, build, config | Log defect if V2 requirement is active and test setup is right |
| UI test cannot find button | DOM/locator changed, slow render, or button actually missing | Screenshot, DOM, API status, UX criteria | Separate test issue from functional defect and fix the right layer |
| Test fails only in CI | Shared data, environment, race, or flaky test | Execution order, logs, timestamps, seeds, resources | Isolate test, find root cause; never blindly ignore |
| Old tests PASS, yet customers are mischarged | Weak oracle or missing case for new scenario | Traceability table, new requirements, incidents, real data | Add cases and observation points to catch the missed failure mode |

### Result Triage Workflow

~~~mermaid
flowchart TD
    A["Test PASS/FAIL after change"] --> B["Verify build, policy, data, and environment"]
    B --> C{"Does oracle still match finalized requirements?"}
    C -->|No| D["Clarify requirement; update expected/test with review"]
    C -->|Yes| E{"Is test observing the right conditions and outputs?"}
    E -->|No| F["Fix setup, fixtures, locators, or observation method"]
    E -->|Yes| G{"Does product behavior meet requirements?"}
    G -->|No| H["Log defect, diagnose, and fix product"]
    G -->|Yes| I["Keep evidence; check for risk gaps"]
    D --> J["Re-run tests and related regression"]
    F --> J
    H --> J
    I --> K["Evaluate coverage and residual risks"]
    J --> K
~~~

**Never update expected results just because actual differs from expected.** First determine whether the difference comes from an approved requirement change or an unintended failure. Conversely, do not file a defect when the system obeys the new policy while an old test was not updated.

## 6. How to Identify Which Parts of the Test Suite Must Change

Do not treat every code change as a reason to run or rewrite all tests with one blanket rule. Perform **change impact analysis**:

### Step 1 — Understand the Change and Its Applicability Boundaries

Read new requirements/acceptance criteria, API contracts, design changes, and assumptions about data, feature flags, roles, and versions. Identify which behaviors **intentionally changed** and which **must stay stable**.

With V2, Gold's threshold and the fee calculation basis changed; Standard without vouchers stayed the same. Those are two test groups requiring different treatment.

### Step 2 — Map Affected Paths

~~~mermaid
flowchart LR
    A["Fee policy V2"] --> B["Cart / membership / voucher"]
    B --> C["Quote API"]
    C --> D["Fee calculation service"]
    D --> E["Order creation API"]
    E --> F["DB / invoice"]
    E --> G["Payment / notification"]
    C --> H["Checkout UI"]
~~~

This diagram illustrates a sample data flow. In a real project, use the verified architecture and call graph. A change in the fee service can impact display, persistence, and billing, so test planning must examine the whole chain.

### Step 3 — Build a Change → Risk → Test Traceability Matrix

| Change ID | Change / Affected Area | Risk If Tests Not Updated | Existing Tests | Tests to Update / Add |
| --- | --- | --- | --- | --- |
| CH-01 | Add Gold tier, 400,000 threshold | Wrong fee for Gold customers | SH-01…03 Standard only | SH-05, SH-06, plus invalid tier |
| CH-02 | Evaluate threshold after voucher | Wrong free shipping on discounted orders | SH-01…03 discount 0 only | SH-04, SH-07, SH-08; plus invalid vouchers |
| CH-03 | Quote API passes tier and net | UI displays different fee from Order API | Old API tests lack tier | Contract/integration and system tests |
| CH-04 | Order retry after timeout | Order/charge processed twice | Single happy path | Retry, idempotency, and DB consistency |
| CH-05 | V1/V2 split config | Applying wrong policy version | Single-env tests only | Feature flag and cohort/region effective tests |

IDs are illustrative. Every project should link changes, requirements, tests, defects, and builds so reviewers can trace why a case was added, edited, or removed.

### Step 4 — Decide Action per Test Case

Each test falls into one of these dispositions:

| Disposition | When Appropriate | Conditions to Maintain |
| --- | --- | --- |
| **Keep unchanged** | Protected behavior and oracle unchanged | Test still runs on new config and holds regression value |
| **Update expected/oracle** | Requirement confirmed to have changed | Documented evidence of new policy, clearly scoped updates |
| **Update data/fixture** | New states, data types, timestamps, or setup | Representative, independent, reproducible data |
| **Fix test mechanics** | API contract, locator, runner, or dependency changed | Never weaken assertions or mask failures |
| **Add tests** | New partitions, boundaries, states, roles, or failure modes | Clear goal and oracle, avoiding pointless duplication |
| **Defer / block** | Missing environment, data, or dependency | Record BLOCKED/NOT RUN and residual risk explicitly |
| **Retire / remove** | Feature permanently retired or purely redundant case | Reviewed with logged rationale; ensure risk coverage stays intact |

For old tests covering V1 while V1 remains supported, you do not have to delete them: keep them in a V1 regression set, tag the policy, and run them only under V1 configuration. Once V1 is retired, retain requirement traceability and retirement rationale in test management history.

### Step 5 — Separate Change-Verification Tests from Unchanged-Behavior Protection

**New-feature tests** verify V2 implements the new policy properly. **Regression tests** protect features and rules that must remain unaffected, such as invoice totals, authorization, order creation flow, or regions excluded from V2.

New tests become regression tests in subsequent cycles. Classification helps select risk-based execution scopes without permanently locking a case into one label.

## 7. Seven-Step Workflow for Updating a Test Suite After a Change

A practical cycle can include seven steps:

### 7.1. Receive Change Signals Early

Signals come from user stories, change requests, architecture designs, pull requests, partner contracts, incidents, log analysis, usage telemetry, customer feedback, or support tickets. Bring test reviews into **refinement and change reviews**, instead of waiting for red CI builds.

### 7.2. Clarify Oracles with Owners

Confirm requirements and intended purpose. If business has not finalized pre- vs. post-voucher rules, keep the item marked **needs clarification**; never treat one implementation or old test as the sole source of truth.

Record oracle versions or applicability conditions: effective dates, feature flags, regions, customer segments. Two valid policy versions coexisting is not a defect if the system routes correctly.

### 7.3. Analyze Risk and Scope

Consider impact, likelihood, complexity, recently touched code, defect history, and uncertainty. Monetary errors or duplicate payments usually demand deeper testing than minor UI styling tweaks.

Do not rank tests by count alone. Pick the right **type of evidence**: boundary values for thresholds; decision tables for multi-rule logic; state transitions and fault injection for retries; concurrency tests for parallel processing; UAT for comprehension of a new flow.

### 7.4. Update Test Designs, Data, and Environments

For affected cases, update preconditions, data, actions, expected results, observation points, test levels, test types, and environments. Decide which tests automate effectively and which need manual or exploratory execution.

For automated tests, review test changes like production code: keep meaningful assertions, control test data, avoid overusing fixed sleeps, and avoid over-mocking to the point of hiding integration bugs.

### 7.5. Run Targeted Cases, Then Appropriate Regression

Run fast tests directly covering the change first, then check ripple effects. For defect fixes, **confirmation testing/retest** answers "does the observed failure still occur?"; **regression testing** answers "did the change break related behavior?".

Depth and breadth depend on risk. Full-system suites may run on a schedule, before major releases, or on high-risk changes, while targeted tests run on every code update.

### 7.6. Analyze FAILs and Flaky Tests

Never automatically assume every test failure is a product defect. Check requirements, data state, build, config, mocks, execution timing, and test quality. If flakiness comes from a real race condition, it may signal a severe product defect; if from bad waits or shared data, fix test mechanics and document why.

### 7.7. Update Traceability, Reports, and Residual Risks

Record which changes were tested, which cases were added/edited/removed, rationale, outcomes, reviewers, and untested gaps. At release, know **which evidence applies to the current build and policy**.

## 8. Managing Test Data as Understanding and Products Evolve

Test suites grow stale not just because scripts age, but because **static data stops being representative**. Under V2, old test data with all vouchers set to 0 never exercises the modified logic.

### 8.1. A Purpose-Driven Test Data Catalog

| Data Group | Example | Risk Detected |
| --- | --- | --- |
| Normal data | Standard 600,000, no voucher | Core flow |
| Below/at/above boundary | Gold net 399,999 / 400,000 / 400,001 | Wrong comparison operator |
| Interaction data | Gold gross 410,000, discount 10,001 | Using gross instead of net |
| Invalid data | Negative discount or discount > gross | Broken validation or negative totals |
| Prior state | Used or expired voucher | Wrong state policy enforcement |
| Ordering and concurrency | Order retry after lost response | Duplicate writes or inconsistent state |
| Authorization / actor | Client sends Gold tier on a Standard account | Trusting untrusted client data |
| Environment specifics | V1/V2 feature flags, multiple delivery zones | Wrong config or applicability scope |

**Do not use sensitive real data** if synthetic or anonymized data satisfies test goals. If representative production-derived data is needed, obey project data governance rules.

### 8.2. Managing Fixtures and Reproducibility

Stable tests require:

- Creating/initializing data before tests to a known state; cleaning up or rolling back afterward.
- Avoiding order dependencies, shared accounts, and leftover records.
- Controlling time when testing effective dates/vouchers; recording timezone, clock source, and rounding policy.
- Logging seeds when generating random data and saving minimal failing cases from property-based/fuzz tests.
- Distinguishing mocks, sandboxes, and real integrated systems in reports.

For example, an "active voucher" test using real system time will eventually FAIL once the voucher expires. That is not automatically a product defect; tests need controlled-clock fixtures or freshly generated valid vouchers. However, never "fix" it by deleting expiration checks if expiration is a protected risk.

## 9. How Should Regression Suites Be Organized and Refreshed?

Not every change requires running all tests immediately, yet scope selection must be justified. Suites can be layered:

| Test Tier | Purpose | Illustrative Timing |
| --- | --- | --- |
| **Smoke / minimal checks** | Confirm build starts and critical flows are not obviously broken | Every deployment to a test environment |
| **Targeted change tests** | Directly verify changed behavior and key boundaries | Every relevant requirement or code change |
| **Risk-focused regression** | Protect areas with high ripple risk or severe consequences | Pull requests or pre-release per risk assessment |
| **Broader regression** | Catch out-of-band interactions and cumulative risks | Scheduled or key release milestones |
| **Exploratory / acceptance / nonfunctional** | Explore undefined scenarios, user value, performance, security, compatibility | Based on risk and release goals |

Tiers can overlap; this is an organizational suggestion, not a mandate for one specific CI layout. If a change touches core payment mechanics, teams may run broader and deeper checks even when only a few lines of code changed.

### 9.1. Do Not Measure Quality by Test Count

500 near-identical tests checking one path can be worth less than 50 tests selected around risk, state, boundaries, and integration. Useful indicators should answer:

- Do critical requirements, risks, and journeys have designed and executed tests?
- How many cases are **executable** on the current build? How many PASS, FAIL, BLOCKED, NOT RUN, or INCONCLUSIVE?
- Which code branches/paths actually executed, and where are oracles or data still weak?
- Do post-release defects point to failure modes not yet modeled?
- Which tests are redundant, unstable, or overly costly relative to their value?

**100% statement/line coverage** only shows lines executed per measurement; it does not prove conditions, math, or outcomes are right. **100% test pass** reflects only executed cases under their corresponding oracles and environments.

### 9.2. Purposeful Use of Mutation Testing

Mutation testing injects small deliberate code changes to see if the suite catches them. For example, mutating `net >= 400_000` to `net > 400_000`. If the suite does not fail, a Gold test at the exact 400,000 boundary may be missing.

Mutation scores signal test sensitivity without proving all defects are covered; some mutants are equivalent, infeasible, or out of scope. Apply selectively to critical logic rather than chasing a score as an end in itself.

### 9.3. Leaving Room for Exploratory Testing and Production Learning

Automated regression excels at checking known behavior. **Exploratory testing** discovers new questions when features, contexts, or risks are not fully understood. Customer support feedback, safe telemetry, logs, incidents, and UAT findings are vital prompts for test updates.

After any significant defect, ask: "What condition triggered it? Why did old tests miss it? Should we update oracles, data, environments, test levels, or techniques?" Feed answers into the testing backlog so new understanding becomes lasting detection capability.

## 10. Maintaining Automation Without Creating More False Alarms

UI/API changes often turn automated tests "red" even when business behavior is intact. Yet editing tests solely to turn them green can strip away protection.

### 10.1. Signs Requiring Attention

| Signal | Risk to Test Suite | Remedy |
| --- | --- | --- |
| Tests use positional locators or brittle CSS | False failures when layout shifts | Use stable semantic locators like accessible roles or test IDs where appropriate |
| Using `sleep(5)` to wait | Both slow and flaky across environments | Wait for conditional events/states with defined timeouts |
| Shared data across multiple cases | Outcomes depend on run order or concurrency | Isolated fixtures, resets, dedicated data |
| Assertions check only HTTP 200 | Passes despite corrupted data/money/state | Add oracles for response bodies and critical side effects |
| Mocks return overly idealized results | Hides real-world contract, timeout, and retry bugs | Contract/integration tests; fault injection where appropriate |
| Overly long E2E testing many behaviors | Hard to diagnose failures, slow, unstable | Split by goal; push logic checks down to suitable layers |
| Auto-rerunning every failure until green | Easily hides intermittent product defects | Keep first-fail evidence alongside rerun results; investigate root causes |

### 10.2. Tests Need Reviews Too

When changing an automated test suite:

1. Review the change rationale against requirement/change IDs.
2. Verify expected results independently of the code under test, especially monetary and permission rules.
3. Ensure critical old tests still keep coverage evidence or clear replacements.
4. Exercise new tests against both passing data and fault-triggering conditions.
5. Check speed, stability, and whether tests risk leaking data/secrets.

You do not need to write tests to test every line of simple test code; instead, review oracles, probe boundary cases, and use techniques like mutation testing where risk justifies it.

## 11. Deciding Whether to Keep, Update, Defer, or Retire Old Tests

Test code should not accumulate indefinitely just to grow numbers. Yet **deleting tests** can open regression gaps, so decisions must rest on value:

| Situation | Disposition |
| --- | --- |
| Requirement still active, test stable, critical risk | **Keep**, even if the test is years old |
| Requirement changed and test has outdated oracle | **Update** per agreed criteria; log history |
| Feature remains, but new architecture introduces new risks | **Keep relevant cases + add** state, integration, or load checks |
| Pointlessly duplicated test adding no new conditions or oracles | **Merge or remove after review**, proving critical coverage stays intact |
| Feature retired / end-of-life | **Stop running** per policy, keep rationale and version; preserve needed historical evidence |
| Test blocked by environment | **Mark BLOCKED**, prioritize removing blocker, never convert to PASS |
| Flaky test reflecting a hazardous race/mechanism | **Investigate and fix source of instability**, do not simply drop assertions |

Example: previously V1 granted free shipping on gross; V2 uses net. If customers still use V1, keep V1 tests in a separate group and run them when changes affect V1. Once V1 is officially deprecated and unsupported, V1 tests can retire after review—while noting that retirement **does not mean** V1 never needed testing.

## 12. Measuring the Effectiveness of Test Suite Updates

A test update should improve **risk assessment capability**, not merely raise PASS percentages. Evaluate along multiple axes:

| Metric / Signal | What It Reveals | Misinterpretation to Avoid |
| --- | --- | --- |
| **Requirement/risk coverage** | Which requirement or risk IDs have linked tests and outcomes | One linked test does not mean every risk branch is verified |
| **Boundary and state coverage** | Key partitions, thresholds, and transitions exercised | Partition models may miss newly introduced conditions |
| **Defect detection** | Did it catch important failures the old suite missed? | High bug report volume does not automatically equal high test quality |
| **Defect leakage / escaped defects** | Which failures surfaced after tested stages? | Needs release context and impact weighting; do not count totals blindly |
| **Flaky rate / stability** | Do tests yield consistent conclusions across equivalent reruns? | Flakiness can be a product defect, not always a test bug |
| **Feedback time** | Does the team get test results early enough to fix efficiently? | Fast pipelines help little if oracles are weak |
| **PASS/FAIL rate with denominator** | Status of cases **executed and concluded** | Never mix BLOCKED/NOT RUN into PASS |
| **UAT / operational feedback** | Did the suite protect user needs and operability? | Small-sample UAT results do not automatically generalize to all users |

For example, a pre-change report of "300/300 tests PASS" may be less informative than a post-change report: "310 tests designed; 302 PASS, 3 FAIL, 3 NOT RUN, 2 BLOCKED; Gold boundaries and post-voucher net are covered, while payment retries still lack environment support." The latter clearly communicates what is known and what is missing.

### 12.1. Residual Risks Must Be Stated Explicitly

The team may have tested policy V2 on staging, yet not tested all promo codes, delivery zones, clocks at midnight rollovers, or heavy promotional load. Gaps must be recorded, prioritized, and assigned owners; marking something "out of test scope" does not make product risk vanish.

## 13. Example Plan for Updating a Test Suite for a Release

Suppose the team has two days before releasing V2, constrained by staffing and environments. A sensible risk-based plan could be:

| Illustrative Priority | Test Area | Rationale | Expected Output |
| --- | --- | --- | --- |
| High | Standard/Gold and post-voucher net boundaries | Directly affects customer charges | Confirmed oracle; SH-01…08 executed |
| High | Reconcile Quote API, Order, DB/invoice | Discrepancies between displayed and persisted amounts | Integration tests for monetary consistency |
| High | Retries / duplicate orders if ordering architecture also changed in this release | Financial and data consequences | Retry/idempotency tests or documented blockers |
| Medium | Delivery zone matrix and V1/V2 split config | Policy applicability scope could be wrong | Zone, flag, and account-cohort tests |
| Medium | Voucher validity at time boundaries | Time conditions are error-prone | Tests with controlled clocks and data |
| Context-dependent | Fee display formatting on secondary screens | Impact varies with user traffic and critical flows | Results and untested risks logged |

This ranking is not universal across projects. If the release changes only policy V2 **without** touching retry logic, keep focused transaction regression and widen scope per historical risk; if it also swaps queue infrastructure, raise concurrency testing priority.

### 13.1. Change-Based Test Suite Review Form Template

~~~text
Change ID: CH-02
Description: Shipping policy V2 evaluates threshold using net after voucher
Oracle source: V2 policy approved by business owner
Build / config: Build X, feature flag V2 enabled

Key risks:
  - Under/over-charging fees when vouchers push net across threshold
  - Quote API and persisted order records use different monetary bases

Tests kept unchanged:
  - SH-01, SH-02, SH-03 (Standard, no voucher)
Tests with updated oracles:
  - SH-04 (gross 510000, discount 20000 => net 490000)
New tests:
  - SH-05, SH-06, SH-07, SH-08; invalid voucher/role tests
Related regression:
  - Quote API, order creation, invoice, payment, order status

Environment and data:
  - Staging, Standard/Gold accounts, isolated test vouchers
  - DB reset; log request IDs and config

Results:
  - PASS/FAIL/NOT RUN/BLOCKED/INCONCLUSIVE per case
  - Linked defects and changes if any

Gaps:
  - Untested zones/campaigns, load, and network failure modes
Decision:
  - Owner and next verification/mitigation steps
~~~

## 14. Common Pitfalls

| Misleading Statement | Consequence | Accurate Understanding |
| --- | --- | --- |
| "CI has been green for months, so tests don't need updating." | New risks lack corresponding cases and oracles. | Review tests against changing requirements, usage, and environments. |
| "Pesticide paradox means old tests are useless." | Deleting valuable regression safeguards. | Keep critical invariants, add new variants and insights. |
| "Simply adding lots of tests makes us safer." | Raises duplication, slowness, and cost without targeting risk. | Prioritize goals, data, oracles, and proper test levels. |
| "When a test goes red, update expected to match actual." | Easily legitimizes defects. | Confirm policy first; distinguish intended changes from failures. |
| "Green tests mean zero defects remain." | Overgeneralizing beyond tested data and environments. | Report coverage alongside assumptions and residual risks. |
| "Backend changed, UI didn't, so tests stay unchanged." | Misses races, retries, consistency, and dependency bugs. | Evaluate design/integration and add trigger conditions. |
| "Just rerun flaky tests until green." | Masks intermittent product or test defects. | Preserve first-fail evidence, find root cause, fix and verify. |
| "Passing mock tests prove real integration works." | Misses partner contracts, states, and timing. | Add contract/integration tests according to risk. |
| "Deleting broken tests is cleanup." | Can erase critical coverage. | Review rationale, replacement tests, and support scope. |
| "We updated test code, so no need to re-validate user needs." | Tests may protect behavior users find unhelpful. | Combine verification with validation/UAT when changes affect usage. |

## 15. Practice Exercises

### Exercise 1 — Keep, Update, or Add Tests?

A store has policy V1 giving free shipping from 500,000 VND pre-discount. V2 sets thresholds at Standard 500,000 and Gold 400,000, both on **post-voucher** totals.

For each case below, choose **keep**, **update oracle**, **add**, or **retire conditionally**, and explain:

1. Standard gross 499,999, voucher 0, expected fee 30,000.
2. Standard gross 510,000, voucher 20,000, expected fee 0 under V1.
3. Gold gross 400,000, voucher 0, previously had no test.
4. V1 policy test still running under the V1 feature flag for a legacy customer segment.
5. Old UI test using positional element locators now fails after a layout change, while users still see the right fee.

**Suggested Answers:**

1. Keep, because the oracle and conditions remain valid.
2. Update expected to 30,000 **after confirming** V2 and data are accurate.
3. Add case with expected 0, plus 399,999 and 400,001 if boundary coverage is needed.
4. Keep and scope to V1; retire only when that policy is officially decommissioned.
5. Diagnose the locator and fix test mechanics if it is a test bug; ensure the fee assertion remains, never deleting the test just to turn CI green.

### Exercise 2 — Interpreting 100% PASS

After a new release, a report reads "250/250 tests PASS." In the first month, customers complain about wrong shipping fees when using vouchers, and the system only had tests for `discount = 0`.

**Questions:** Is the 250/250 report false? Why did failures still happen? How would you expand the suite?

**Hint:** The number may be true for **the executed cases**; the error is inferring the suite covers all risks. Verify the new rule, add post-discount net boundaries, voucher/tier interactions, API–DB/invoice checks, and report coverage gaps explicitly.

### Exercise 3 — Architecture Changed, Requirement Unchanged

Order creation previously wrote synchronously to the DB, and now sends messages to a queue. The requirement remains **one valid order intent must not create two orders when the client retries with the same idempotency key**.

List at least **four** cases or conditions to consider beyond the happy path.

**Hint:** Back-to-back duplicate requests; two parallel requests; response lost after DB commit; consumer reprocessing after crash; out-of-order messages; checking order count and DB side effects. Conditions must match the confirmed idempotency mechanism and system contract.

### Exercise 4 — Diagnosing Why a Test Is Flaky

An expired-voucher test PASSes on developer machines yet FAILs in CI at certain times of day.

Provide three hypotheses and verification steps, then propose a fix.

**Hint:** Timezone mismatch between local and CI; test runtime outlasts voucher validity; shared fixture data. Log timestamps and timezones, freeze/inject clocks, create vouchers in controlled states, isolate data. If the product genuinely miscalculates timezones, file a defect rather than increasing wait tolerances.

### Exercise 5 — Risk-Based Traceability Table

Suppose there are three risk IDs:

- **R-01:** wrong shipping fee at threshold boundaries.
- **R-02:** duplicate orders created after retry.
- **R-03:** customers fail to understand the displayed shipping policy during checkout.

Build a table with columns **risk ID → goal → test/activity → oracle → data/environment → gaps**.

**Hint:** For R-01 use unit/integration + 400,000/500,000 net boundaries; for R-02 use concurrency/integration + DB reconciliation; for R-03 use UAT with representative customers, observing how they explain the fee and total payment. A purely automated suite may cover R-01/R-02 well yet remain insufficient for R-03's validation goal.

### Exercise 6 — When Can Tests Be Retired?

A team wants to delete 80 tests for policy V1 because V2 is rolled out to most customers. However, one region still uses V1 via a feature flag.

**Questions:** Should they delete them immediately? What evidence is needed to decide?

**Hint:** Do not delete all of them while V1 remains supported. Confirm regions/cohorts still on V1, support requirements, risk level, replacement tests, and V1 sunset plans. Once V1 officially ends, review retirement, update traceability, and retain the decision record.

## 16. Checklist for Updating a Test Suite

Before declaring the test suite aligned with a new release, check:

- [ ] Listed changes in **requirements, architecture, data, integrations, environments, or user needs**.
- [ ] Clearly separated **existing rules still valid** from **new rules**.
- [ ] Confirmed test oracles by **version and applicability scope**; never altered expected merely because actual differed.
- [ ] Performed risk/impact analysis with traceability from **change/risk → requirement → test → result**.
- [ ] Reviewed new boundary values, partitions, states, permissions, and combinations.
- [ ] Checked critical **side effects**, not just HTTP status codes or UI text.
- [ ] Fixtures, time, environments, feature flags, and test data are representative, independent, and reproducible.
- [ ] Retained tests remain valuable; edited/added/retired tests have documented rationale and reviews.
- [ ] Included targeted tests, retests, regression, and non-functional/acceptance checks if risk requires.
- [ ] Investigated root causes of flaky tests; FAIL results never hidden by blind reruns or dropped assertions.
- [ ] Reports separate PASS, FAIL, BLOCKED, NOT RUN, and INCONCLUSIVE with clear denominators.
- [ ] Decision-makers know which risks remain **unverified** and the mitigation/follow-up plan.

## 17. Key Takeaways

A test suite is a **verification model** built on current understanding of the product, users, data, architecture, and risks. When those elements change, the model must be revisited. Running unchanged test code repeatedly remains useful for regression, yet generates zero evidence for new scenarios the tests never asked about.

**Keep tests protecting critical behaviors, update outdated oracles and conditions, add tests for new risks, investigate unstable tests, and retire obsolete cases with traceable decisions.** The ultimate goal is not owning the largest or always-green suite, but having **timely, reliable, relevant evidence** to guide quality decisions for an evolving product.
