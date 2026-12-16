# Distinguishing Product Defects from Errors in Test Code or Test Data

> **Learning Objective:** After this lesson, learners will be able to distinguish **product defects**, **test code defects**, **wrong test data**, **unsuitable test environments**, and **flaky tests**; explain why a failed test alone is not enough to conclude the product has a bug; verify *test oracles*, preconditions, and evidence; build a repeatable triage workflow; file issues under the right category; and prevent both *false positives* and *false negatives*.

This lesson belongs to the **Defects and Failures** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**. The module builds software testing fundamentals from *error – defect – failure*, *verification – validation*, test levels and types, test case design, data/environment, manual vs. automated testing, and defect management to risk-based coverage evaluation.

**Central question:** When a test turns red, what is actually wrong: the product under test, the test itself, the test data, or the test execution context? To fix the right thing, you must first find the right cause.

## 1. A Failed Test Is a Signal to Investigate, Not a Conclusion

Suppose a CI pipeline runs 300 tests: 299 pass, and one test named `shouldApplyDiscountAtMinimum` fails because the system does not apply the promo code for a 500,000 VND order. There are at least four possibilities:

1. The product uses `subtotal > 500000` even though the requirement states **from 500,000 VND upward**, i.e., `subtotal >= 500000`.
2. The product works rightly, yet the test wrote the **wrong expected value**: 20% off instead of 10%.
3. The test created an **expired or exhausted promo code**, yet expected applying it to succeed.
4. The test ran in an environment whose **clock, config, account, or dependent service** differed from the defined preconditions.

The same `FAIL` line does not reveal its origin. Testers must collect evidence to distinguish them. Conversely, a `PASS` test does not prove the product is right: the test might skip boundary cases, lack substantive assertions, or derive its expected result from the faulty logic itself.

**Principle:** Classify by **actual behavior + independent source of truth + run conditions + reproducible evidence**, never solely by the red/green color of a test runner.

## 2. Reviewing Error, Defect, and Failure Before Locating the Source

| Term | Meaning | Example |
|---|---|---|
| **Error (human mistake)** | Mistake in understanding requirements, designing, coding, writing tests, or creating data. | Test author misreads “10% off” as “20% off”. |
| **Defect/Fault** | Discrepancy in a work product: app code, test code, spec, data, or config; capable of causing wrong behavior. | Assertion expects 120,000 VND instead of 60,000 VND for a 600,000 VND order. |
| **Failure (wrong runtime behavior)** | Observed behavior fails to meet required results under specified conditions. | Test expects 120,000 VND discount, while app function returns 60,000 VND. |

Two distinct questions apply:

- **Where is the failure observed?** E.g., in the application, in the test runner, during data setup, or during integration with an external system.
- **Where does the defect or underlying cause reside?** It could be product code, test code, test data, configuration, infrastructure, or unclear requirements.

The distinction matters: a failed assertion **is a failure of the test in the technical sense**, yet is not automatically a **product failure against right requirements**. Likewise, not every interrupted test run is a code defect: an unavailable downstream service or failed setup script can prevent the test from evaluating the product at all.

### 2.1. The product must be checked along two dimensions

- **Verification:** does application behavior obey the specification, API contract, and agreed rules?
- **Validation:** do the specification and how the product operates truly meet actual user/business needs?

If both the test and the application rely on a flawed specification, the test can pass. In that case, review the specification with an authorized business owner rather than tweaking the assertion just to match product output.

## 3. Root-Source Map: Do Not Lump Everything into “Product Bug”

| Source category | Description | Example | Initial handling |
|---|---|---|---|
| **Product defect – logic** | Product code yields results violating confirmed requirements. | Promo eligibility condition uses `>` instead of `>=`. | Open product issue; fix logic, add regression test. |
| **Product defect – integration/config** | Interface contract or configuration within product scope is wrong. | API returns wrong status or prod auth config omits a valid role. | Isolate component, check contract, fix managed config/code. |
| **Test code defect** | Test assertion, step sequence, mock, checker, or wait condition is wrong. | Test waits on wrong selector or expects 20% off instead of 10%. | Fix test, validate oracle, preserve real-bug detection. |
| **Test data/fixture defect** | Prepared data for the test fails preconditions, is inconsistent, or is stale. | Coupon expired, nonexistent ID, customer exhausted usage limit. | Fix fixture/seed/setup, check data isolation and lifecycle. |
| **Test environment/infra issue** | Service version, env vars, clock, network, resources, or permissions in test env are unsuitable. | CI points to wrong staging API or DB migrations did not run. | Fix environment and pre-test readiness checks. |
| **Unstable / flaky test** | Same code and intended conditions give different outcomes unintentionally. | Test passes locally, fails intermittently from race condition or shared data. | Gather multi-run evidence, check sync, data, infra; don’t rush to assign cause. |
| **Unclear requirement/test oracle** | No independent standard exists to tell right from wrong. | “Apply discount to total” without stating before or after shipping fee. | Clarify rule with business, update criteria, then conclude. |

**Classification note:** If **production** data is corrupt and users see wrong results, that can be a **product quality or business-data issue**, not dismissed as a fixture bug merely because data is involved. Similarly, a config error in a live system can fall under product/ops responsibility. Category names reflect **the source of the problem and scope of impact**, not merely the file type.

## 4. Running Example: Promo Code GIAM10

### 4.1. Business-confirmed rules

Suppose a store has promo code **GIAM10**:

- Orders with an **eligible total of 500,000 VND or more** receive **10% off**.
- The code must be **unexpired** at check time.
- In this example, usage caps, max discount caps, shipping fees, and taxes are excluded.
- Monetary values use whole VND integers; examples use divisible amounts to avoid rounding debates.

Initial *test oracle* example table:

| Eligible total | Code status | Right discount | Reason |
|---:|---|---:|---|
| 499,999 VND | Active | 0 VND | Below threshold. |
| **500,000 VND** | **Active** | **50,000 VND** | Right at threshold still applies. |
| 600,000 VND | Active | 60,000 VND | 10% of 600,000 VND. |
| 600,000 VND | Expired | 0 VND | Fails precondition. |

This table is a reference **independent of the function under test**, derived from business rules. That is the linchpin for distinguishing real bugs from test bugs.

### 4.2. Case A: Defect resides in product code

Simplified TypeScript example:

~~~ts
type Coupon = {
  minimumVnd: number;
  rate: number;
  expiresAt: string; // UTC ISO-8601 string, consistent format
};

export function discountVnd(
  subtotalVnd: number,
  coupon: Coupon,
  nowUtc: string
): number {
  if (nowUtc >= coupon.expiresAt) return 0;

  // DEFECT: > condition excludes the exact threshold case.
  if (subtotalVnd > coupon.minimumVnd) {
    return Math.round(subtotalVnd * coupon.rate);
  }

  return 0;
}
~~~

Reproduction test with active code:

~~~ts
const coupon = {
  minimumVnd: 500_000,
  rate: 0.10,
  expiresAt: "2027-02-28T00:00:00.000Z",
};

const nowUtc = "2027-02-27T00:00:00.000Z";

expect(discountVnd(500_000, coupon, nowUtc)).toBe(50_000);
// Actual: 0; per requirement: 50_000.
~~~

**Evidence to classify as a product defect:** (1) Business-confirmed rule includes the exact threshold; (2) data/clock match preconditions; (3) function returns 0 at exact 500,000 VND; (4) with same data, changing `>` to `>=` returns the right result without breaking 499,999 VND. File a product bug report and regression tests for both sides of the boundary.

### 4.3. Case B: Error resides in the test assertion

Keeping the **10%** discount rule. Another test writes:

~~~ts
expect(discountVnd(600_000, coupon, nowUtc)).toBe(120_000);
~~~

The function returns **60,000 VND**, matching 10%. The assertion expects **120,000 VND** (20%), so the test fails even though product output for this case is right. This is a **test code or test oracle defect**; adjust expected to **60,000 VND** after verifying against rules—never alter the product just to make the test green.

Similarly, tests can use stale selectors, read the wrong response field, compare timestamps in the wrong time zone, or calculate expected values in inconsistent units (VND vs. thousands of VND).

### 4.4. Case C: Error resides in test data

The test assumes the code is active, yet the fixture is already expired:

~~~ts
const expiredCoupon = {
  minimumVnd: 500_000,
  rate: 0.10,
  expiresAt: "2027-01-01T00:00:00.000Z",
};

expect(discountVnd(600_000, expiredCoupon, nowUtc)).toBe(60_000);
~~~

With `nowUtc` on 27/02/2027, the coupon is expired. The app returning **0 VND** is right. The test fails due to **invalid preconditions**. Clarify the test’s intent:

- If testing a valid code, change the fixture to an active coupon and verify setup conditions.
- If testing an expired code, expected must be 0 and the test name must reflect the rejection case.

Similar issues occur when tests use an **unauthorized** account, an **already paid** order, a **nonexistent** customer ID, **uncommitted** data, or shared data mutated by another test.

### 4.5. Case D: Test passes yet hides a real bug

A meaningless test:

~~~ts
const actual = discountVnd(500_000, coupon, nowUtc);
expect(actual).toBe(actual); // Always true for normal numbers.
~~~

It “passes” whether the function returns 0 or 50,000. A subtler variant is **using the application function itself to compute expected**: when product logic is wrong, expected is wrong too, creating a *false negative*. Tests need expected values derived independently from rules or a trustworthy independent check.

> **Summary of the four cases:** Product violates rules → fix product. Test expects wrong value → fix test code. Data fails preconditions → fix setup/fixture. Test checks nothing meaningful → improve oracle so defects aren’t missed.

## 5. Test Oracle: What Ground Truth Proves the Product Wrong?

A **test oracle** is the basis for deciding which output/behavior is right under given input conditions. An oracle can come from:

- Business-agreed requirements and acceptance criteria.
- API contracts, schemas, data invariants, or domain rules.
- Decision tables, boundary examples, and approved results.
- A verified reference system, within well-understood equivalence bounds.
- Invariants or *metamorphic relations* when exact concrete values are hard to specify.

Example metamorphic relation for an uncapped, eligible, unrounded 10% discount: raising total from 600,000 to 700,000 VND must increase discount by 10,000 VND. However, this relation **cannot replace** checking the 500,000 threshold; a function buggy at the threshold still satisfies the relation for inputs above the threshold.

### How to handle a wrong expected value?

1. **Do not blindly edit expected to match actual** without understanding why they differ.
2. Trace back to original requirements and confirm the rule with an authorized owner.
3. Check for unstated conditions: time, fees, taxes, permissions, state, rounding, API version.
4. Lock concrete examples and record the reason for updating the test or requirement.
5. Fix the product only if evidence confirms its behavior is wrong.

A good test must explain **why this expected value is right**, rather than saying “because the old test used to pass”.

## 6. Matrix of Test Signals and Product Health

Assuming we have an agreed ground truth of right behavior and sufficient evidence to tell right from wrong in the **case under review**:

| Product state | Test reports PASS | Test reports FAIL |
|---|---|---|
| Product meets requirements | **True negative**: no false alarm raised. | **False positive**: false alarm, usually caused by test/fixture/environment/oracle. |
| Product violates requirements | **False negative**: test misses real bug. | **True positive**: test catches real bug. |

This terminology treats **test fail as an alarm of a product problem**. Other literature may define “positive” differently; state your convention when measuring.

Not every test failure fits cleanly into those four cells right away:

- **Blocked/Not run:** Test could not run or reach observing product behavior due to environment/setup failure.
- **Inconclusive:** Data exists yet the oracle is unclear, signals conflict, or reproduction is lacking.
- **Flaky:** Multiple runs yield different signals; investigate whether the product has contention or only the test is unstable.

**Do not label something a false positive too early.** An erratic test failure can be the first signal of a real race condition in the product.

### Impact of misclassification

- Labeling a **test bug** as a **product bug** → developers investigate the wrong place, alter working app code, and break accepted behavior.
- Labeling a **product bug** as **flaky/test bug** → users continue suffering, defect gets buried.
- Labeling **bad production data** as **bad test data** → overlooks real-world data quality issues.
- “Turning CI green” by disabling assertions → loses regression detection capability.

## 7. Triage Workflow: From Red Test to Evidence-Backed Conclusion

A simple yet repeatable workflow:

~~~mermaid
flowchart TD
  A["Test reports FAIL or aborts"] --> B["Preserve evidence: version, logs, inputs, timestamp"]
  B --> C{"Did execution reach checking product behavior?"}
  C -- "No" --> D["Inspect setup, data, environment, infrastructure"]
  C -- "Yes" --> E["Compare expected against requirements/oracle"]
  E --> F{"Is oracle clearly grounded?"}
  F -- "No" --> G["Clarify requirements and expected"]
  F -- "Yes" --> H["Verify preconditions and data"]
  H --> I{"Data/environment valid?"}
  I -- "No" --> D
  I -- "Yes" --> J["Reproduce independently, narrow variables"]
  J --> K{"Does product behavior violate requirement?"}
  K -- "Yes" --> L["File product defect and evidence"]
  K -- "No" --> M["Investigate assertions, test code, mocks, timing"]
  K -- "Unclear" --> N["Keep investigating; gather more evidence"]
  D --> O["Fix setup/environment; rerun under controlled conditions"]
  G --> O
  M --> O
  O --> P["Verify test still catches real bugs"]
~~~

### Step 1 — Preserve initial evidence

Record before editing or retrying: test name, build/commit, branch, runtime version, environment, timestamp and time zone, inputs, status code, actual/expected, logs, request/correlation ID, screenshots if needed, seed/fixture version. Redact sensitive data in reports.

**Why?** Modifying a fixture and rerunning immediately can erase evidence of the original failure, leaving the team unsure whether they fixed the test or masked a product defect.

### Step 2 — Confirm the test actually checks what it intends to check

Read the test name, intent, test condition, assertions, setup, and teardown. Separate:

- **Arrange:** what data and conditions are created?
- **Act:** which function is called, with what inputs?
- **Assert:** which values, states, or side effects are checked against which oracle?

Check whether the test aborted during setup, login, or connection before executing business logic. An `ECONNREFUSED` error to a test database does not prove pricing calculation logic is wrong.

### Step 3 — Check data and state before calling the product

- Does the fixture have all required fields, right types, units, and referential integrity?
- Does the data exist, is it committed, synced, and on the right tenant/account?
- Could another test have mutated shared data?
- Are datetimes within intended validity windows and time zones?
- Are permissions, quotas, order/customer state, and other implicit preconditions accounted for?

If a test requires an “active coupon” yet the coupon is expired, note **data fails preconditions**, then re-evaluate the product after supplying valid data. Never infer an app bug solely from an input violating preconditions.

### Step 4 — Check environment and test doubles

- Is the SUT (*system under test*) running the right build/commit/config/schema?
- Do env vars and endpoints point to the right test environment?
- Do stubs/mocks return the right contract and intended scenario?
- Does the sandbox have limits, rate limits, quotas, or differing feature flags?
- Are dependent services ready? Are DB migrations and seeds finished?
- Does the test depend on clock, locale, filesystem, time zone, or run order?

A **wrong mock** is a test-suite issue; yet a **product trusting a confirmed wrong API contract** can also be a product defect. Check contracts and integration provider evidence to decide.

### Step 5 — Minimal reproduction and controlled comparisons

Rerun **a single test** with fixed data and verified environment; optionally repeat deliberately a few times to gather instability signs. If appropriate, invoke the API/logic directly with identical input and inspect logs and persisted state.

Vary **one variable at a time**:

| Comparison | Possible inference | Limitation |
|---|---|---|
| Old fixture fails, verified fixture passes | Data likely caused setup/test error. | Check whether old data was a valid input the product must still handle. |
| Same input, old code passes, new code fails | Suggests regression in new build. | Config, migrations, and dependencies might also differ. |
| Same build, solo run passes, parallel run fails | Suggests shared data, race/timing, or resource limits. | Race condition may be a real product bug. |
| UI test fails, API and business state are right | Likely selector/sync/UI assertion issue. | Broken UX in UI can still be a product defect. |
| Manual test under right conditions reproduces wrong output | Strengthens product defect evidence. | Needs right oracle; manual steps can still share wrong preconditions. |

### Step 6 — Triage tentatively, assign owner, and re-verify

Triage outcomes can include:

- **PRODUCT_DEFECT:** evidence shows product fails confirmed behavior.
- **TEST_CODE_DEFECT:** assertion, setup script, mock, selector, or test control is wrong.
- **TEST_DATA_ISSUE:** fixture/seed/state does not meet intended conditions.
- **TEST_ENV_ISSUE:** test execution system is not in specified condition.
- **REQUIREMENT_GAP:** right/wrong undetermined because spec or oracle conflicts.
- **INVESTIGATING/FLAKY:** signal insufficient to conclude; needs hypotheses and further evidence.

Status names are **workflow suggestions**, not mandatory standards. One test failure can involve **multiple sources**. For example, a test uses invalid data and the product also mishandles invalid input relative to contract; that may warrant **two separate issues**. Do not force one label when multiple causes coexist.

## 8. Distinguishing False Positive, False Negative, and Flaky Test via Scenarios

### 8.1. False positive — false alarm

Authorized users may view their own orders. A test creates a `viewer` role account without granting order permissions, then expects HTTP 200. The API returns 403 per contract. The test failing **does not prove API authorization is broken**; fix preconditions or reconfirm access rules.

Cost of false positives: wasted investigation time, blocked pipelines, alert fatigue. If false positives linger, teams start ignoring failures and miss real bugs hiding among them.

### 8.2. False negative — missed real bug

A test checks only HTTP 200 when updating an order’s price without checking **total amount in the database**. The API returns 200 yet saves the wrong amount. The test passes despite a product defect. Add assertions on **business postconditions**, not status codes alone.

Another example: a test sets up and asserts the same wrong state, or uses a stub always returning “pretty” data, failing to catch crashes when the real service returns invalid data.

### 8.3. Flaky test — unstable signal

An ordering test depends on `sleep(1000)`; sometimes the page loads faster, sometimes slower. Replace with waiting for a **deterministic condition**, e.g., API returning completed status or the target element appearing, with a reasonable timeout.

Yet if the API occasionally creates **two** orders when receiving two close requests, that may be a **product race condition**. Rerunning until pass does not erase the failure evidence. Preserve traces and inspect real data state.

**Never use “rerun until green” as a default solution.** Controlled retries can measure recurrence rates, yet pipelines and reports must surface unstable tests and assign ownership to resolve them.

## 9. Designing Test Data to Avoid False Errors

### 9.1. Every test needs self-verifiable preconditions

For a test “customer has remaining coupon uses”, include setup creating a fresh customer, active code, and verifiable usage count; do not rely on a shared hardcoded account used repeatedly beforehand.

Pseudocode example:

~~~text
ARRANGE:
  customer = createTestCustomer(uniqueId)
  coupon = createTestCoupon(
    minSubtotal = 500000,
    percent = 10,
    expiresAt = fixedFutureTime,
    remainingUses = 1
  )
  order = createDraftOrder(customer, eligibleSubtotal = 500000)
  assertSetup(customer, coupon, order)

ACT:
  result = applyCoupon(order, coupon.code, fixedClock)

ASSERT:
  result.discountVnd == 50000
  order.discountVnd == 50000

CLEANUP:
  removeTestEntitiesCreatedForThisCase()
~~~

This is a **thinking template**, not an API available in a specific system. If cleanup fails, report it separately so it does not pollute subsequent tests.

### 9.2. Principles to uphold

| Principle | Benefit | How to verify |
|---|---|---|
| **Independent** | Tests do not affect each other on reruns or parallel runs. | Run solo, in reverse order, and in parallel under suitable conditions. |
| **Repeatable** | Defects reproduce without relying on luck. | Explicit seed/version, fixed time, recordable input data. |
| **Risk-representative** | Hits boundaries, nulls, permissions, states, large counts, special chars. | Trace test data back to test conditions and risks. |
| **Consistent and valid** | Does not accidentally test the wrong flow from broken setup. | Verify foreign keys, tenant, role, validity, and state before act. |
| **Lifecycle-controlled** | Prevents long-lived data from expiring or being altered by other tests. | Setup/teardown, isolated namespaces, transactions, or isolated envs. |
| **Safe and secure** | Avoids exposing personal data or triggering real transactions. | Synthetic/anonymized data, sandboxes, dedicated accounts, least privilege. |

Do not use real customer data without authorization. For payment, email, or external-impact flows, use sandboxes/doubles and ensure test steps never trigger real charges or notifications.

### 9.3. Commonly confused data mistakes

- **Hardcoded IDs:** Test uses `orderId = 42`, yet seed data lacks this order.
- **Drifting time:** Token/coupon created last month has expired today.
- **Residual state:** Yesterday’s test confirmed/cancelled the order; today reuses that exact order.
- **Shared data:** Test A deletes a customer Test B is using in parallel CI runs.
- **Schema mismatch:** Fixture lacks a new post-migration field; product works properly on valid input.
- **Locale/unit mismatch:** Test writes `1,500` meaning 1,500 VND while app parses differently; or confuses VND with smaller units.
- **Unrealistic mocks:** Mock always returns immediate 200; real service sometimes returns 202 and finishes asynchronously.

**Invalid** data can be an intentional test target. In that case, expected must be a **rejection response, contract format error, or safe handling**; do not “fix” invalid data into valid data if you are testing invalid input handling itself.

## 10. Reading Logs and Evidence Along Exact Boundaries

When debugging, separate layers:

~~~text
Test runner
  -> test setup / fixture / mock
  -> request sent to SUT
  -> actual response / state of SUT
  -> assertion / reporter
  -> cleanup
~~~

If setup fails to create a coupon, failure occurred **before checking the product**. If SUT receives valid input and returns wrong output, inspect product logic. If SUT returns right output yet assertion fails, fix the test. If cleanup corrupts data for the next test, the bug lies in **the test suite**, even if the affected test fails at a later step.

A useful evidence bundle:

1. **Run identity:** commit, pipeline/run ID, environment, timestamp.
2. **Reproducible input:** redacted payload, fixture version/seed, permissions, and state.
3. **Sourced oracle:** acceptance criteria, requirement ticket, or API contract, with concrete examples.
4. **Actual:** status code, response body, DB/log state, request/correlation ID.
5. **Comparisons:** with valid data, solo/parallel runs, other builds, other systems.
6. **Conclusion and confidence:** what is proven, what remains a hypothesis.

Never put tokens, passwords, card numbers, or full personal details into bug reports or attached logs. Redaction must not strip fields needed to reproduce; use test IDs and controlled logging.

## 11. Distinguishing Situations Across Test Levels

| Test level/type | Common product bugs | Common test or data bugs | Priority evidence |
|---|---|---|---|
| **Unit test** | Wrong boundary conditions, formulas, state transitions. | Wrong assertion, wrong mock args, shared test state. | Pure function, minimal input, independent oracle. |
| **Integration test** | API contract violations, data mapping, transactions. | Stale stub, mismatched DB seed, missing connection perms. | Contract, request/response, schema, and transaction logs. |
| **System/E2E test** | Unfinished journeys, UI/backend state mismatch. | Stale locator, timing, duplicate data, wrong browser. | Video/trace, network, post-action data, UI version. |
| **Acceptance test** | Business flow fails real needs. | Ambiguous acceptance criteria, unrepresentative demo data. | Business discussions, approved examples, actual outputs. |
| **Performance test** | Fails latency/resource targets under defined load. | Load generator underpowered, shared env throttled, wrong measurement. | Load scenario, server/client metrics, config, and measurement window. |
| **Security test** | Data leak, privilege escalation, missing policy controls. | Test account missing prerequisites, scanner false positive, mock lacks context. | Auth rules, request/response trace, confirmed impact and scope. |

Across all levels, the approach remains **verifying the oracle, preconditions, environment, and observed behavior before assigning cause**.

## 12. Two Report Templates: Product Defect and Test Issue

### 12.1. Product bug example

~~~text
ID: PAY-DISCOUNT-031
Type: PRODUCT_DEFECT
Title: GIAM10 rejected when eligible subtotal is exactly 500,000 VND
Version: build 2.8.1-rc2, Staging
Rule: "500,000 VND or more gets 10% off", approved ticket
Preconditions: Coupon active; customer unused; order has no fees/taxes
Reproduction steps:
  1. Create test order with eligible subtotal exactly 500,000 VND
  2. Apply GIAM10
  3. Read API response and order total
Expected: Discount 50,000 VND, total 450,000 VND
Actual: Discount 0 VND, reports minimum order not met
Control check: 499,999 VND rejected rightly; 500,001 VND discounted
Evidence: request ID, redacted logs, test run
Impact: Customers right at threshold miss campaign discount
~~~

### 12.2. Test-data issue example

~~~text
ID: TEST-DATA-014
Type: TEST_DATA_ISSUE
Title: applyDiscountValidCoupon test fails because coupon fixture expired
Test: shouldApplyDiscountForEligibleOrder
Version: CI run 845, build 2.8.1-rc2
Required precondition: Coupon active at execution time
Actual fixture: expiresAt = 2027-01-01T00:00:00Z
Simulated test time: 2027-02-27T00:00:00Z
Observation: API rejects expired coupon per contract
Control check: With active fixture, API returns right result
Fix direction: Generate controlled expiry and assert preconditions
Post-fix verification: Valid-code test passes; expired-code test still rejects
~~~

**Difference:** A product bug report focuses on *behavior failing requirements*. A test-data issue focuses on *setup conditions failing test intent*. Both require reproduction data and an expected source, avoiding emotional guesswork.

## 13. How to Fix Tests Without Masking Real Bugs

When the error is confirmed to lie in test/test data:

- **Fix the root cause:** align expected to rules, make fixtures satisfy preconditions, align mocks to contracts, wait on conditions instead of fixed `sleep`.
- **Keep or add control cases:** e.g., test one active coupon and one expired coupon; test both sides of boundary; test authorized and unauthorized users.
- **Ensure meaningful assertions:** verify key postconditions (amounts, states, persisted data), not just “no exception” or HTTP 200.
- **Rerun under controlled conditions:** unit tests, related tests, and integration flows when needed, confirming real bugs are still caught.
- **Do not disable tests just to boost pass counts:** temporarily quarantining a flaky test requires a reason, owner, deadline, and tracking for residual risk.

Be especially wary of “It passed before”. A test may have passed because data happened to align, a mock was too permissive, or a product defect went untriggered. Past pass history is a signal, **not an oracle**.

## 14. Metrics to Improve Test Reliability

Metrics worth considering:

| Metric | What it is used for | Limitation |
|---|---|---|
| **Test failure rate due to test/setup/env** | Identify sources of pipeline noise. | Depends on classification rules; says nothing directly about product quality. |
| **Flaky rate by test/config** | Find tests needing sync/data fixes. | Requires enough runs and env awareness; cannot infer cause from rate alone. |
| **Time to triage a failure** | Measure cost to reach an actionable conclusion. | May rise due to genuinely complex bugs, not just poor tests. |
| **Escaped production bugs by severity** | Check what risks pre-release layers still miss. | Ticket counts depend on reporting practices and usage scale. |
| **Reopen rate** | Reflects insufficient fixes or verification. | Read reopen reasons; never use to judge individuals. |
| **Requirement, boundary, and risk coverage** | Determine whether critical failures have suitable tests. | Not synonymous with code coverage percentage. |

**False negatives are hard to measure directly** because missed bugs are unknown until found; combine production bugs, exploratory testing, independent reviews, mutation testing where appropriate, and incident analysis. **False positives** also require consistent definitions: a test failing from a bad fixture does not mean every non-product failure shares the same cause or impact.

Do not judge testers solely by bugs found or developers solely by green tests. The goal is **trustworthy signals and reduced product risk**.

## 15. Practice Exercise: Classify Four Test Failures

**Context:** API `POST /orders/{id}/apply-coupon` must apply GIAM10 for eligible orders from 500,000 VND when the coupon is active and the customer has uses left. The testing team sees four events:

| Event | Log/situation | Reference information |
|---|---|---|
| **A** | Order 500,000 VND, active coupon, API reports ineligible. | Business confirms “from 500,000” includes 500,000; 500,001 order works. |
| **B** | Order 600,000 VND, API discounts 60,000; test expects 120,000 so fails. | Coupon rule is 10%, no other cap in scenario. |
| **C** | Test expects 60,000 discount; API reports expired code. | Coupon fixture expired last month; test did not recreate it. |
| **D** | Test sometimes creates two orders when intending one on retry. | Rerun sometimes passes; unclear if test sent two different requests or product mishandled retry. |

### Tasks

1. **Tentatively** classify A–D as product defect, test code, test data, or needs investigation; explain using oracle and preconditions.
2. For D, propose at least **three pieces of evidence** to collect before concluding.
3. Write minimal regression test cases for A, covering 499,999, 500,000, and 500,001 VND.
4. State how to fix B/C so the tests retain the ability to catch real bugs.
5. If tests repeatedly fail due to expired data, propose setup improvements and effectiveness evaluation criteria.

### Suggested answers and reasoning

**A — Product defect (strong basis):** valid input, clear oracle, product rejects valid boundary value. File bug, inspect comparison condition, and test both sides of threshold; check UI and stored state too if needed.

**B — Test code/oracle defect:** expected 120,000 contradicts 10%; fix expected to 60,000 after checking rules, keeping assertion on actual amount.

**C — Test data issue:** code was expired, so API rejecting per contract is right. If testing active code, create an unexpired coupon and assert preconditions; add a separate test expecting rejection for expired codes.

**D — Insufficient evidence:** save request IDs, idempotency key (if any), payload and timing of each request, actual order states, backend logs, retry config, concurrency, and behavior on fixed test data. If the test sent two requests lacking shared intent due to bad setup, fix the test; if the product received the same request twice and created two orders violating contract, handle as a product defect. Both causes can coexist.

**Regression tests for A:**

| Data | Conditions | Expected |
|---:|---|---|
| 499,999 VND | Active coupon, uses left | Reject; discount 0 VND. |
| **500,000 VND** | Active coupon, uses left | Accept; discount 50,000 VND. |
| 500,001 VND | Active coupon, uses left | Accept; discount per 10% rule and finalized rounding rule. |

To improve C: create fixtures using fixed timestamps or clock injection, set relative expiry against a controlled test clock, ensure idempotent setup and isolated data. Track failures caused by expired fixtures, triage time, and repeatability; also retain tests verifying expired codes are properly rejected.

### Self-check questions

1. Why does a failed test not prove the app has a defect, and a passing test not prove the app is right?
2. When the product returns 403 and the test expects 200, which conditions must be checked?
3. How does a test oracle differ from test data?
4. When is “wrong” data a test-data issue, and when is it a product-quality issue?
5. Why can retrying flaky tests mask an application race condition?
6. What evidence must a bug report carry to distinguish a product defect from a fixture issue?

**Answer guidelines:** (1) Test runner compares behavior only against test-supplied logic/oracles, which may be wrong or incomplete. (2) Authorization contract, role, tenant, resource permissions, token, and account status. (3) Oracle defines *what is right*; data provides *inputs/state conditions* to test. (4) A fixture failing preconditions is a test issue; bad real operational data causing failure can be a system/process defect. (5) Retrying can erase the real-bug reproduction run. (6) Requirements, inputs, preconditions, actual/expected, build/env, logs/request IDs, control checks, and confidence level.

## 16. Triage Checklist Before Closing a Test Failure

- [ ] Confirmed an **independent rule/expected result**?
- [ ] Identified **which phase** failed: setup, act, assert, or cleanup?
- [ ] Saved inputs, actual, expected, build, environment, and needed logs?
- [ ] Is test data valid with right permissions, time, state, and data relationships?
- [ ] Do mocks/stubs still match the contract and scenario?
- [ ] Any discrepancies in environment, time zone, locale, DB schema, or service dependencies?
- [ ] Attempted independent reproduction under controlled conditions?
- [ ] If randomness/flakiness appeared, preserved failure evidence and investigated product-bug possibility?
- [ ] Selected issue type based on evidence, noting remaining uncertainties?
- [ ] If fixing test, verified assertion still catches real defects?
- [ ] If fixing product, added regression tests to reduce recurrence risk?
- [ ] Documented residual risk and owner if inconclusive?

---

**Remember:** **A failed test is an investigation signal, not automatically a product bug.** Separate where the signal appears from the root cause, use an independent test oracle, verify data and environment, reproduce under control, and only then classify. Fixing the right source cuts debug time, prevents false alarms, and above all avoids turning tests green by accidentally hiding real bugs.
