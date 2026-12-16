# Learning Path from Terminology to Building Your Own Test

## 1. Goal of This Lesson

Software testing is the activity of gathering evidence to evaluate product quality and uncover risks. Beginners often start by clicking around the UI and observing results; a methodical tester knows **which rule is being checked, why that scenario was selected, what the right result must be, and what evidence needs saving**.

In module **VALIDATION_TESTING_FUNDAMENTALS**, we build our foundation from distinguishing *error, defect, and failure*, understanding *verification* and *validation*, recognizing test levels and types, all the way to designing test cases, data, and environments, choosing manual or automated approaches, logging defects, and evaluating risk-based coverage.

After this lesson, you will be able to:

1. Explain testing terms and apply them accurately in a practical scenario.
2. Turn a business requirement into testable conditions and clear expected results.
3. Design, execute, and record at least one repeatable test case.
4. Recognize when to test at the unit, integration, system, or acceptance level, and when to favor manual or automated testing.
5. Report a failed result with enough detail for others to reproduce, then evaluate which requirements and risks have been checked.

**End-of-lesson deliverable:** a small test case suite for a promo-code feature, a sample execution log, and a sample bug report. The rules for this feature are **learning assumptions**, not defaults automatically applicable to every e-commerce system.

## 2. Learning Map: From “Right or Wrong?” to Test Evidence

| Stage | Question to Answer | Artifact to Produce | Sign of Completion |
| --- | --- | --- | --- |
| 1. Master terminology | How do human mistakes, flaws in the product, and observed errors differ? | Error → defect → failure relationship map | Distinguish all three concepts with examples |
| 2. Understand check intent | Did we build right per spec and solve the right need? | Requirement list, ambiguities | Separate verification and validation |
| 3. Define scope | At what level and of what type should we test? | Test scope and risks | Pick levels matching the rules under review |
| 4. Design | What are inputs, actions, preconditions, and expected outputs? | Test suite with IDs | Includes valid, invalid, and boundary cases |
| 5. Prepare and run | What data, environment, and evidence are required? | Reproducible execution results | Record expected, actual, and status |
| 6. Feedback and improve | When results fail, how to report? Have key areas been covered? | Bug report, risk coverage matrix | Others can verify and decide next tests |

No fixed number of mouse clicks guarantees quality. Start from **requirements and risks**, then pick scenarios with the strongest defect-detection power.

## 3. Stage 1 — Mastering the Language of Testing

### 3.1. Error, Defect, and Failure Are Not the Same

| Concept | Nature | Example |
| --- | --- | --- |
| **Error** (human mistake) | A wrong action, decision, or reasoning during analysis, design, coding, or operations | Developer misinterprets “from 500,000 VND” as “over 499,000 VND” |
| **Defect / bug** (flaw) | A flaw present in requirements, design, source code, or other artifacts | Source code allows applying code when subtotal is only 499,999 VND |
| **Failure** (runtime incident) | Actual system behavior diverges from required behavior | User with a 499,999 VND cart still receives the discount |

The typical causal chain is **error → defect → failure**, though having a defect does not mean users see a failure right away. A flaw may sit in an unexecuted code branch or surface only under specific data and environment conditions. A failure can also stem from configuration, infrastructure, or data; pinpointing which defect caused it requires investigation.

Related concepts:

- **Test condition:** an aspect to check, e.g., “minimum order threshold.”
- **Test case:** set of preconditions, inputs, actions, expected results, and pass/fail criteria.
- **Test oracle:** reference for knowing what result is right, such as finalized requirements, calculation rules, API contracts, or confirmed business logic.
- **Test suite:** group of test cases organized to run for a shared purpose.
- **Test evidence:** proof such as logs, screenshots, API responses, before/after data, and timestamps.
- **Regression testing:** re-checking functions at risk of being affected after changes.
- **Retesting / confirmation testing:** re-running a reported failing scenario to confirm the fix works.

**Key reminder:** “I saw a weird output” is only an observation. “This is a defect” requires an agreed expected behavior plus evidence of the discrepancy.

### 3.2. Verification and Validation Answer Two Different Questions

| Activity | Core Question | Promo Code Example |
| --- | --- | --- |
| **Verification** | Was the product built rightly according to defined requirements, designs, and rules? | Comparing the 10% discount formula, 500,000 VND threshold, and 100,000 VND cap against the spec |
| **Validation** | Does the built product satisfy real usage needs and business goals? | Checking whether buyers understand code rules, know why a code was rejected, and check out smoothly |

Verification can occur via requirements reviews, design reviews, static analysis, and testing. Validation typically requires evaluating the product in real or near-real usage contexts. Both complement each other: a feature may follow its specification while that specification fails to solve the real user problem.

### 3.3. Test Levels, Types, and Execution Methods Are Separate Axes

**Test levels** describe the component scope being tested:

| Level | Primary Target | Example |
| --- | --- | --- |
| Unit / component | A function, class, or isolated logic unit | Function computing discount from order subtotal |
| Integration | Interactions among components | Cart API calling promo service and saving post-discount amount |
| System | Complete system | Buyer enters code in UI and sees updated checkout total |
| Acceptance | Conformance to user/business acceptance conditions | Business rep confirms promo flow matches campaign rules |

**Test types** describe the attribute to evaluate: *functional* checks features, *performance* checks speed and load, *security* checks security risks, *usability* checks ease of use, *accessibility* checks accessibility, and more.

**Execution method** can be manual or automated; **approach** can be dynamic (running the system) or static (reviews, analysis without running). For example, a unit test can be functional and automated; system testing can still be performed manually. Do not conflate these classification axes.

## 4. Stage 2 — From Business Description to Testable Requirements

Consider the cart promo-code feature. To focus on testing techniques, we **establish this illustrative specification**:

| Requirement ID | Rules Agreed in the Example |
| --- | --- |
| R1 | Only the exact code **SAVE10** is accepted. |
| R2 | Eligible goods subtotal must be **500,000 VND or more**; shipping fee does not count toward this threshold. Assume no other discounts apply. |
| R3 | Code deducts **10% of eligible goods subtotal**, up to **100,000 VND** max. Fractional discount amounts are rounded down to whole VND. |
| R4 | Expired codes cannot be applied. |
| R5 | The code cannot be stacked twice on the same order. |

Setting clear rules provides a **test oracle**: with subtotal 500,000 VND, an active unused SAVE10 code gives an expected discount of 50,000 VND. With subtotal 1,200,000 VND, expected discount is 100,000 VND due to the cap.

However, real specifications often contain ambiguities. Before testing, ask the product owner questions like: “Is goods subtotal measured before or after other discounts?”, “Which timezone governs code expiration?”, “If invalid, which error messages are acceptable?”, “Can different promo types combine?” **Never invent an expected result and call the product buggy** without a confirmed source.

A good way to inspect requirements is checking whether each rule answers four points: *applicability condition, expected behavior, non-applicable cases, and how to observe results*. The more quantitative and clear the rule, the more repeatable the test cases.

## 5. Stage 3 — Selecting Scenarios Likely to Expose Bugs

You do not need to test every value from zero to millions of VND. Group inputs and sample purposefully.

### 5.1. Equivalence Partitioning and Boundary Values

**Equivalence partitioning** splits data into groups expected to be processed by the same rule—such as subtotal below 500,000 VND vs. 500,000 VND and up; valid vs. invalid code; active vs. expired code.

**Boundary value analysis** focuses on state-transition points. For the 500,000 VND threshold, test **499,999, 500,000, and 500,001** VND. For the 100,000 VND discount cap, testing 999,990, 1,000,000, and 1,000,010 VND shows the discount rising to the cap and then holding flat.

| Data | What to Confirm | Expected Discount When SAVE10 Active |
| --- | --- | ---: |
| 499,999 VND | Just below threshold | 0 VND |
| 500,000 VND | Exact threshold | 50,000 VND |
| 500,001 VND | Just above threshold; rounding rule | 50,000 VND |
| 999,990 VND | Just before discount cap | 99,999 VND |
| 1,000,000 VND | Exact discount cap | 100,000 VND |
| 1,000,010 VND | Beyond discount cap | 100,000 VND |

### 5.2. Decision Tables for Combined Conditions

Applying a discount depends simultaneously on the code, active status, and order subtotal. Decision tables prevent overlooking combinations:

| Valid Code? | Active? | Subtotal ≥ 500,000 VND? | Outcome |
| --- | --- | --- | --- |
| Yes | Yes | Yes | Apply 10%, capped at 100,000 VND |
| Yes | Yes | No | No discount |
| Yes | No | Yes | No discount |
| No | Yes | Yes | No discount |
| No | No | No | No discount |

If the product adds an “already applied” state, test state transitions **unapplied → applied → applied again**. Re-applying must not increase the discount.

**Practical tip:** favor boundary values for numeric rules, decision tables for multi-condition combinations, and state-transition checks for history-dependent behaviors.

## 6. Stage 4 — Writing Your First Test Case

A test case must hold enough detail for another person to run without guessing. Minimal template:

| Field | What to Record |
| --- | --- |
| ID & name | Stable identifier clearly stating behavior to check |
| Requirement / priority | Link to requirement and priority level |
| Preconditions | System state, data, and access permissions before running |
| Test data | Exact inputs, including currency, timestamps, or state |
| Steps | Repeatable ordered actions |
| Expected result | Correct, measurable or observable outcome |
| Actual result | Real result upon execution; leave blank during design |
| Status / evidence | Pass, Fail, Blocked, Not Run, plus evidence path if any |

**Example test case TC-02 — Apply code right at the 500,000 VND threshold**

- **Requirements:** R1, R2, R3. **Priority:** High.
- **Preconditions:** Test system ready; cart contains items totaling exactly 500,000 VND; SAVE10 active and not yet applied.
- **Data:** code = SAVE10; subtotal = 500,000 VND; shipping = 20,000 VND (excluded from threshold).
- **Steps:** (1) Open cart; (2) verify goods subtotal 500,000 VND; (3) enter SAVE10; (4) click Apply; (5) observe discount and total payable.
- **Expected result:** Discount equals **50,000 VND**; system indicates code applied; total payable, assuming no other fees, is **470,000 VND** (500,000 + 20,000 − 50,000).
- **Actual at design time:** Not yet run. **Status:** Not Run.

When actually executing, the tester replaces “Not yet run” with observed figures, status, and evidence. If the API returns the right discount yet the UI calculates total payable wrongly, additional integration/system test cases may be needed.

### 6.1. Core Test Case Suite for the Example

| ID | Scenario | Key Data | Expected Result | Requirement |
| --- | --- | --- | --- | --- |
| TC-01 | Just below threshold | 499,999; SAVE10; active | Discount 0 VND | R2 |
| TC-02 | Exact threshold | 500,000; SAVE10; active | Discount 50,000 VND | R1–R3 |
| TC-03 | Exact cap | 1,000,000; SAVE10; active | Discount 100,000 VND | R3 |
| TC-04 | Above cap | 1,200,000; SAVE10; active | Discount 100,000 VND | R3 |
| TC-05 | Invalid code | 650,000; OTHER; active | Discount 0 VND | R1 |
| TC-06 | Expired code | 650,000; SAVE10; inactive | Discount 0 VND | R4 |
| TC-07 | Apply code twice | 500,000; SAVE10; active; applied twice | Total discount stays 50,000 VND | R5 |
| TC-08 | 10% remainder | 500,019; SAVE10; active | Discount 50,001 VND | R3 |
| TC-09 | Shipping fee does not qualify threshold | Goods 490,000; ship 20,000; SAVE10; active | Discount 0 VND | R2 |

This suite is a **risk-based starting point**, not proof that all bugs are gone. A real project may also require concurrency tests (two simultaneous apply requests), code status changing mid-checkout, page refreshes, price recalculation on quantity edits, failed transactions, authorization, and API security.

## 7. Stage 5 — Preparing Data, Environment, and Controlled Execution

### 7.1. Test Data

A test case is valid only when its data puts the system into the exact described state. For TC-06, an **actually expired** SAVE10 record must exist in the test data store; merely naming a record “expired” does nothing if the system still considers it active.

Specify clearly:

- **Input data:** subtotal, code, active status, apply count, shipping fee.
- **Source and creation:** fixtures, seed data, cart creation API, or test accounts.
- **Independence:** each case should reinitialize cart and promo state so prior runs do not affect later ones.
- **Repeatability:** freeze time or use a controlled clock when testing expiration dates; fix timezone and currency if relevant.
- **Data protection:** prefer synthetic data; never put real personal info, auth codes, or secrets into logs and screenshots.

### 7.2. Test Environment

Record environment name (local, test, staging), app/build version, pricing configuration, database/fixtures, browser or device, external services in use, and run timestamp. For payment integrations, use a suitable sandbox/mock to keep results stable.

Check **preconditions** before logging Fail. If the test service is unreachable or required data cannot be created, the proper status may be **Blocked** with a reason; do not equate environment failures with functional bugs.

### 7.3. An Illustrative Execution Record

| Field | Illustrative Example |
| --- | --- |
| Test case | TC-02 |
| Build / environment | checkout-demo / staging-test |
| Initial data | Cart 500,000 VND, ship 20,000 VND, SAVE10 active |
| Expected | Discount 50,000 VND; total payable 470,000 VND |
| Actual (simulated) | Discount 50,000 VND; total payable 470,000 VND |
| Result | **Pass** |
| Evidence | Screenshot filename or log/response with run ID, if available |

This table only shows **how to log results**; “Actual” numbers are simulated to teach form completion, not output from a real product run.

### 7.4. Choosing Manual or Automated Testing

| When to Favor Manual | When to Favor Automated |
| --- | --- |
| New flows, evolving requirements, needing to observe UX and uncover surprises | Clear, stable rules executed repeatedly on a frequent basis |
| Assessing message clarity, user interaction, exploratory bug hunting | Regression testing of boundary values and data combinations |
| Full automated oracle is hard, human/business feedback needed | Quantitative expected outcomes and controllable data/environments |

Both forms combine well. For instance, **automate discount math checks at unit/API levels**, then **manually test UI flow and messaging**. Never measure automation solely by script count: unstable scripts or ones lacking meaningful assertions just add noise.

A minimal automated test in **pytest** can look like this. This is **illustrative code showing the target function signature**; module and function names must match the actual codebase:

~~~python
import pytest

from app.checkout import calculate_coupon_discount_vnd


@pytest.mark.parametrize(
    "code,subtotal_vnd,is_active,expected_vnd",
    [
        ("SAVE10", 499_999, True, 0),
        ("SAVE10", 500_000, True, 50_000),
        ("SAVE10", 500_001, True, 50_000),
        ("SAVE10", 999_990, True, 99_999),
        ("SAVE10", 1_000_000, True, 100_000),
        ("SAVE10", 1_200_000, True, 100_000),
        ("OTHER", 650_000, True, 0),
        ("SAVE10", 650_000, False, 0),
        ("SAVE10", 500_019, True, 50_001),
    ],
)
def test_coupon_discount(
    code, subtotal_vnd, is_active, expected_vnd
):
    actual_vnd = calculate_coupon_discount_vnd(
        code=code,
        subtotal_vnd=subtotal_vnd,
        is_active=is_active,
    )
    assert actual_vnd == expected_vnd
~~~

The test snippet covers only **discount calculation** under one assumed signature. It does not verify re-apply behavior (R5), excluding shipping fee in integrated inputs, UI updates, concurrent requests, or message quality. Those require appropriate integration/system cases.

## 8. Stage 6 — When Testing Fails: Reporting a Reproducible Bug

Suppose TC-01 runs on a test build with the **hypothetical observation**: a 499,999 VND cart still receives a 49,999 VND discount. Per R2, discount must be 0 VND. Write a report based on this discrepancy.

### Sample Bug Report

| Field | Illustrative Value |
| --- | --- |
| Bug ID | BUG-COUPON-001 |
| Title | SAVE10 still applies discount when goods subtotal is 499,999 VND |
| Requirement / Test case | R2 / TC-01 |
| Environment | staging-test, checkout-demo, build recorded in the run |
| Preconditions | Cart has no promo applied, subtotal 499,999 VND, SAVE10 active |
| Steps to reproduce | Open cart → enter SAVE10 → click Apply → inspect discount |
| Expected | No discount because subtotal is below 500,000 VND |
| Actual (simulated) | Displays 49,999 VND discount |
| Frequency | Undetermined; repeat runs needed to verify |
| Evidence | Screenshot, API response, request ID, and post-run cart data |
| Suggested severity | High if it impacts accuracy of payable amounts; verify against project guidelines |
| Status | New / Open per project workflow |

**Severity** reflects impact when the defect occurs; **priority** reflects fix order. A billing bug may carry high severity, while exact priority also depends on impact scale, release timing, and team decisions.

Once developers fix it, re-run **TC-01** to confirm the original bug is gone (*retest*), then run boundary and cap cases like **TC-02, TC-03, TC-04** to catch unintended side effects (*regression test*). If non-reproducible, add more run data and conditions; do not guess root causes without evidence.

## 9. Evaluating Coverage Against Requirements and Risk

Counting test cases or Pass rates is insufficient to conclude quality. Evaluate simultaneously **which rules were checked**, **how critical those rules are**, **what conditions remain untested**, and **how trustworthy results are**.

### 9.1. Requirement → Test Case Traceability Matrix

| Requirement | Representative Test Cases | Core Conditions | Potentially Uncovered Risks |
| --- | --- | --- | --- |
| R1 | TC-02, TC-05 | Exact code and wrong code | Lowercase code, whitespace, Unicode |
| R2 | TC-01, TC-02, TC-09 | 500,000 boundary, exclude shipping | Subtotal changing between apply and checkout |
| R3 | TC-03, TC-04, TC-08 | Discount cap and rounding | Very large amounts, API/UI math mismatch |
| R4 | TC-06 | Expired code | Expiration instant, timezone, concurrent status update |
| R5 | TC-07 | Applying twice sequentially | Two simultaneous apply requests, timeout retries |

In the example, **5/5 requirements link to at least one test case**, yet that is only **link-level requirement coverage**, not branch, state, combined-flow, or all-risk coverage. High coverage with weak assertions or wrong data still produces untrustworthy results.

### 9.2. Deciding Execution Order by Risk

A practical ordering considers **likelihood × impact**, then evaluates detectability with current tests:

| Risk | Impact If Triggered | Suggested Test Priority |
| --- | --- | --- |
| Over-discounting / exceeding cap | Revenue and billing discrepancy | Very high: boundary and cap at unit, API, system |
| Accepting code below threshold | Misapplied promotion policy | High: TC-01, TC-02, TC-09 |
| Duplicate promo on retried requests | Multiple deductions | High: TC-07 and integration concurrency checks |
| Confusing messages | Users abandon checkout | Medium to high per product: manual testing and validation |
| Layout differences on rare browsers | Inconsistent experience | Rank by user share and actual severity |

When time is tight, do not split effort evenly across everything. Run cases touching **money, consistency, and critical paths** first; then expand to rare combinations and secondary UX. Real ordering should follow product data and the team's accepted risk level.

### 9.3. What Does a Completion Decision Require?

A test suite can be considered sufficient for reporting within an agreed scope when:

- Critical requirements and acceptance criteria have up-to-date test case results.
- All Failed or Blocked tests have logged reasons and are routed to the right owners.
- Severe defects are assessed and resolved, or have an explicit risk-acceptance decision.
- Environment, data, build version, and evidence allow verification.
- Untested gaps are listed transparently alongside potential impact.

**No single Pass rate or coverage figure guarantees “zero remaining bugs.”** A test report communicates quality through evidence together with the observation limits of that evidence.

## 10. Hands-On Exercise: From One Rule to One Test

Use the SAVE10 example and complete these tasks in order:

1. **Explain:** Write 3 sentences identifying hypothetical error, defect, and failure when the app gives a discount to a 499,999 VND cart.
2. **Define oracle:** Pick R2 and R3, write the formula and expected values for 499,999, 500,000, and 1,000,010 VND. For the last input, the discount must stay 100,000 VND.
3. **Design:** Write one new test case for a 490,000 VND cart with a 20,000 VND shipping fee; include ID, preconditions, data, steps, and expected result.
4. **Trial execution:** In a learning environment or mock function, run the test case; log version, actual, Pass/Fail, and evidence. If no app exists to run against, mark **Not Run** and note this is currently a design.
5. **Feedback:** Suppose actual discount is 49,000 VND. Write a bug report with repro steps, expected, actual, and impact. Distinguish severity and priority.
6. **Evaluate:** Link the new test case to R2, name at least two uncovered risks, and propose the next test case.

**Self-grading criterion:** Another reader of your test case can prepare the exact data, repeat the same steps, compute expected results independently, and know how to judge Pass/Fail. If any of those pieces are missing, fix the test case before adding more cases.

## 11. Common Beginner Mistakes

| Habit | Consequence | Fix |
| --- | --- | --- |
| Clicking around a lot without linking to requirements | Hard to explain what was verified | Link test case IDs to requirements or risks |
| Using vague expectations like “system works properly” | No clear Pass/Fail criterion | Specify exact amounts, states, messages, or responses |
| Testing only valid scenarios | Misses boundary and rejection-branch bugs | Add invalid partitions, boundary values, and decision tables |
| Later test data altered by earlier tests | Flaky Pass/Fail results | Reset fixtures/state; log environment and timestamp |
| Marking Fail when the environment is unready | Misrepresents product quality | Separate Fail, Blocked, and Not Run |
| Believing a high automated test count suffices | Can miss business and UX risks | Evaluate oracles, coverage, and user impact |
| Re-running only the failed test after a fix | Misses regressions introduced by the change | Combine retest and regression tests across impacted areas |

From this small exercise, you can apply the same workflow to login, search, order placement, money transfer, or any feature with observable conditions and outcomes: **clarify requirements → identify risks → design oracle and test cases → prepare data/environment → execute and save evidence → report defects → assess missing scope**. That is the foundation for moving further into test design and automation.
