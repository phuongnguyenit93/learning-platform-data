# Testing Shows the Presence of Defects and the Limits of Concluding Absence of Bugs

## 1. Objective: Understanding What a Pass Result Actually Proves

A development team for an e-commerce application runs 300 test cases. All of them **Pass**. The team announces: "Testing is complete, the system has no bugs." On release day, a customer with a cart worth 490,000 VND and a shipping fee of 20,000 VND receives a discount code intended only for orders of 500,000 VND or more. What happened?

The answer relates to a fundamental principle:

> **Testing can show the presence of defects, but not finding bugs through a test suite does not by itself prove that the software is completely free of defects.**

Within the **Testing Principles** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps learners reason from testing evidence within its proper limits: distinguishing error, defect, and failure; understanding verification and validation; designing test cases with fault-detection power; preparing data, state, and environments; combining manual and automated testing; logging defects; and assessing risk-based coverage.

After this lesson, you can:

1. Explain why **one reliable counterexample** can refute the claim "the software is always correct," whereas many passing cases only yield a scoped conclusion.
2. Distinguish **observed incorrect behavior** from **the suspected defect cause**.
3. Identify reasons why tests Pass even while a defect still exists: untriggered conditions, weak oracles, missing observation points, and unrepresentative environments.
4. Select data partitions, boundary values, states, condition combinations, and environments to increase the likelihood of detecting discrepancies.
5. Explain why 100% statement coverage or a high Pass rate still does not guarantee zero remaining defects.
6. Write a test summary clearly stating scope, evidence, gaps, and remaining risks to support release decisions.

**Running Context (Learning Assumption):** An e-commerce application has a SAVE10 promo code that gives 10% off the item subtotal, capped at 100,000 VND, when the item subtotal is 500,000 VND or higher. The shipping fee is not counted toward the threshold. These rules are defined to illustrate testing techniques and do not represent the actual policy of any real business.

## 2. Logical Core of the Principle

### 2.1. Finding One Incorrect Case Differs from Proving All Cases Are Correct

Let:

- \(D\) be the set of conditions that the software is required to handle.
- \(f(x)\) be the actual result when running with condition \(x\).
- \(s(x)\) be the expected result based on a confirmed specification or rule.

If a test identifies a condition \(x_0\) such that:

\[
f(x_0) \ne s(x_0)
\]

then this is **a counterexample** to the claim that the software is always correct across the entire required domain \(D\), provided that the expected result and observation mechanism are reliable.

Conversely, when testing a finite set \(T\) and observing:

\[
\forall x \in T,\quad f(x)=s(x)
\]

we have only confirmed correctness **for the cases in \(T\) under the current measurement**. If \(T\) is only a subset of \(D\), that conclusion does not automatically imply:

\[
\forall x \in D,\quad f(x)=s(x)
\]

The difference between **"there exists one incorrect case"** and **"every case is correct"** is the foundation for understanding this principle.

### 2.2. A Passing Test Has Value, but That Value Has Limits

A passing test is not useless. It shows that in the recorded run, the test's assertions were satisfied. If the data, oracle, environment, and observation points are appropriate, it is **positive evidence** for quality within the tested scope.

| Statement | Level of Justification |
| --- | --- |
| "The 500,000 VND threshold test on build A Passed in staging B." | Verifiable if execution records and run metadata exist |
| "The selected boundary test cases recorded no failures." | Valid within the scope of the selected cases |
| "There are no defects in the discount feature." | Goes beyond the data unless all relevant conditions are proven |
| "The product has no remaining bugs whatsoever." | Absolute claim; cannot be inferred from finite testing |
| "No severe bugs were found within the tested scope; risks remain around retries and concurrency." | Appropriate for risk-based reporting |

**The principle does not say that testing cannot reduce risk.** It helps us use results properly: the higher the quality of evidence, the stronger our confidence generally becomes, without arbitrarily turning uncertainty into zero.

### 2.3. Conclusions Also Depend on What Is Being Verified

Even when every test Passes, a situation can arise where **the specification was not written to match actual needs**. For example, the system applies the promo code strictly according to the spec, yet users misunderstand when the code is valid or cannot see why it was rejected.

- **Verification** verifies that the product is built to conform to the defined requirements and design.
- **Validation** confirms that the solution satisfies its intended purpose and real-world usage context.

Passing verification tests does not automatically prove validation has been achieved. When evaluating quality, we must first define the **claim** to be proven and the corresponding type of evidence.

## 3. Error, Defect, and Failure in the Bug-Detection Process

### 3.1. Each Term Refers to a Different Aspect

| Term | Explanation | SAVE10 Example |
| --- | --- | --- |
| **Error** — human mistake | An incorrect decision, judgment, or action during analysis, design, programming, or operations | A developer misunderstands "item subtotal" as "item subtotal plus shipping" |
| **Defect / bug** — flaw | A flaw residing in a requirement, design, code, configuration, or other work product | The threshold condition mistakenly includes the shipping fee |
| **Failure** — incorrect behavior at runtime | The product exhibits behavior different from the required result | A cart with 490,000 item subtotal + 20,000 shipping still gets a 49,000 discount |

A defect existing in the code does not necessarily cause a failure **on every run**. If a cart has an item subtotal of 600,000 VND, both the correct algorithm and the flawed one that adds shipping return eligible. Only with suitable data does the difference appear.

~~~mermaid
flowchart TD
    A["Human mistake"] --> B["Defect appears in work product"]
    B --> C{"Do run conditions trigger the defect?"}
    C -- "Not yet" --> D["May Pass even though defect still exists"]
    C -- "Yes" --> E["Deviation occurs during processing"]
    E --> F{"Does test have suitable observation points and oracle?"}
    F -- "No" --> G["Deviation may be missed"]
    F -- "Yes" --> H["Failure is detected and evidence is saved"]
~~~

This diagram is an explanatory model. In a real system, a failure can involve multiple causes across code, data, configuration, and infrastructure; one should not declare a root cause merely upon seeing a single symptom.

### 3.2. A Failing Test Does Not Automatically Prove a Product Defect

If a test displays "Expected 50,000, Actual 0," we need to ask:

1. **Is Expected correct?** Has the basis been finalized by the business? Are there other conditions such as an expired code or non-discountable product categories?
2. **Are Preconditions right?** Does the cart have the right item subtotal, does the account have permission, and has the code not been applied previously?
3. **Is the Test harness working properly?** Did the test script read the wrong field or check before processing finished?
4. **Is the Environment appropriate?** Is it the right build, configuration, migration, feature flag, and seed data?
5. **Is Actual reproducible?** Are there a request ID, timestamp, response, and final state for comparison?

When a test executes validly and the result deviates from a reliable oracle, we have grounds to report a defect. However, diagnosing **exactly where the defect resides** still requires investigation.

If a test cannot be run because a service or environment is unavailable, record **Blocked**. Do not turn an environment issue that prevents execution into a Fail result for an untested feature.

### 3.3. The Oracle Is the Condition for Recognizing Incorrectness

A **test oracle** is the basis used to determine the expected result. It can be derived from:

- Approved functional requirements and acceptance criteria.
- API contracts, data rules, and state designs.
- Verified reference calculation models.
- Business rules or applicable regulations confirmed by an authorized person.
- Invariant properties, such as the total discount being non-negative and not exceeding the cap.

If the oracle is wrong, a test can **false-Fail** or **false-Pass**. Therefore, adding more assertions without confirming the source of expected values does not necessarily improve defect detection.

## 4. Practical Example: 100 Passing Tests Still Miss the Threshold Defect

### 4.1. Illustrative Specification

Assume the following rules have been confirmed:

| ID | Requirement |
| --- | --- |
| R1 | SAVE10 applies only when the eligible item subtotal is at least **500,000 VND** |
| R2 | Shipping fee is **not counted** toward the threshold condition |
| R3 | Discount equals **10% of item subtotal**, capped at **100,000 VND**, rounded down to VND |
| R4 | Code must still be active |
| R5 | Do not stack the same code twice on a single order |

Distinguish the discount amount from the total payment. For example, 500,000 item subtotal + 20,000 shipping gives a 50,000 discount, so the total payment is **470,000 VND** if there are no other charges.

### 4.2. An Intentionally Defective Function

~~~python
def calculate_save10_discount_vnd(
    subtotal_vnd: int,
    shipping_vnd: int,
    is_active: bool,
) -> int:
    # INTENTIONAL BUG: shipping fee must not be counted toward threshold.
    is_eligible = subtotal_vnd + shipping_vnd >= 500_000

    if not is_active or not is_eligible:
        return 0

    return min(subtotal_vnd // 10, 100_000)
~~~

The function is simplified merely to illustrate **one defect** in evaluating the threshold condition; it does not yet handle already-applied state or many other rules of a real system.

### 4.3. Why Do Typical Cases Pass?

| Case | Subtotal | Shipping | Active? | Expected Discount | Defective Function Actual | Result |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| TC-01 | 600,000 | 0 | Yes | 60,000 | 60,000 | Pass |
| TC-02 | 750,000 | 30,000 | Yes | 75,000 | 75,000 | Pass |
| TC-03 | 1,200,000 | 0 | Yes | 100,000 | 100,000 | Pass |
| TC-04 | 400,000 | 20,000 | Yes | 0 | 0 | Pass |
| **TC-05** | **490,000** | **20,000** | **Yes** | **0** | **49,000** | **Fail** |
| TC-06 | 490,000 | 20,000 | No | 0 | 0 | Pass |

Cases TC-01 through TC-04 checked real behaviors, but **did not distinguish** the correct algorithm from the algorithm with the wrong threshold check. Only the data in **TC-05** reveals the discrepancy.

TC-06 also shows: the monetary inputs are nearly identical to TC-05, but because the code is inactive, the calculation returns 0; the condition that triggers the defect does not manifest in the output. We must consider **combinations of data and state**, not just a single monetary value.

### 4.4. Writing Fault-Detecting Test Cases

~~~python
import pytest


@pytest.mark.parametrize(
    "subtotal_vnd,shipping_vnd,is_active,expected",
    [
        (400_000, 20_000, True, 0),
        (499_999, 0, True, 0),
        (500_000, 0, True, 50_000),
        (500_001, 0, True, 50_000),
        (490_000, 20_000, True, 0),  # Bug-detecting case.
        (1_200_000, 0, True, 100_000),
        (490_000, 20_000, False, 0),
    ],
)
def test_save10_discount(
    subtotal_vnd, shipping_vnd, is_active, expected
):
    actual = calculate_save10_discount_vnd(
        subtotal_vnd=subtotal_vnd,
        shipping_vnd=shipping_vnd,
        is_active=is_active,
    )
    assert actual == expected
~~~

In this illustration, the **490,000 + 20,000 + active** case will Fail because the function computes a 49,000 discount instead of 0. The test snippet must be wired to the project's real implementation and real data before it can be considered a product test.

**Lesson:** A test case with fault-detection power is one chosen to force the product to distinguish between **correct behavior** and **a plausible failure mode**, rather than merely repeating normal values.

## 5. Four Common Reasons a Defect Persists While Tests Still Pass

### 5.1. Conditions Have Not Triggered the Defect

A defect may only surface under:

- Near-boundary values: 499,999 versus 500,000.
- A rare state: code already applied, order mid-payment, token just expired.
- An unusual action sequence: apply code → reload → edit cart → reapply.
- Multiple concurrent requests, not just sequential actions.
- Slow network, timeout, or timing right at the expiration boundary.

If tests do not touch those conditions, the defect may not produce an observable failure.

### 5.2. The Test Does Not Check the Right Consequence

For example, the UI shows "Valid code," while the amount saved in the database is wrong. If the test only checks the popup, the test can Pass. To conclude correctness of payment amounts, one must check **the discount, total payment, and final data state at the authoritative source**.

### 5.3. The Test Suite Has Weak Oracles or Assertions

Assertions like "HTTP status = 200," "no exception thrown," or "button is clickable" are useful for certain claims, but insufficient to prove many business rules. In billing tests, assertions should verify **the expected amount and eligibility conditions**.

### 5.4. The Environment Is Unrepresentative or the Test Is Flawed

A result on local can differ from staging due to build, feature flags, DB, timezone, data, dependent services, or load. In addition, a test script may skip assertions, read stale data, depend on execution order, or use a mock that always returns success.

These issues do not render all Pass results worthless; they help determine **the reliability and scope of the evidence**.

## 6. The Test Space Expands Very Rapidly

Even the SAVE10 feature depends on many factors:

- **Data:** item subtotal, shipping, quantity, product category, currency.
- **Business conditions:** valid/invalid/expired code, eligible customer, cap.
- **State:** new order, code applied, paid, canceled, pending.
- **Action sequence:** single apply, retry, reload, cart modification, switching accounts.
- **Environment:** build, browser, backend, DB, timezone, feature flag.
- **Timing and load:** concurrent requests, timeouts, background jobs, network loss.

Even assuming 10 subtotal values × 3 shipping tiers × 3 code states × 4 action sequences × 3 network conditions × 2 app versions, we already have:

\[
10 \times 3 \times 3 \times 4 \times 3 \times 2 = 2160
\]

combinations. Real products have far larger numbers of values, states, and orderings. **Testing every single condition exhaustively** is usually infeasible.

Therefore, we must select justified checks: targeting areas where defect probability or failure impact is high, while clearly recording what **has not been tested**.

## 7. Increasing Defect-Detection Power Through Test Design

### 7.1. Equivalence Partitioning

We divide inputs into groups expected to be processed under the same rule:

- Subtotal **below 500,000** and **500,000 or above**.
- Code **active** and **inactive**.
- Code **valid** and **invalid**.
- Order with code **not yet applied** and **already applied**.

Then select representatives from each meaningful partition. Do not write 20 tests all using an 800,000 VND subtotal just to inflate test counts.

**Limitation:** elements within the same partition are not guaranteed to be identical in every hidden aspect. When risk is high or new evidence emerges, refine partitions and run additional tests.

### 7.2. Boundary Value Analysis

| Item Subtotal VND | Code Status | Expected Discount VND | Condition Tested |
| --- | --- | ---: | --- |
| 499,999 | Active | 0 | Just below threshold |
| 500,000 | Active | 50,000 | Exact threshold |
| 500,001 | Active | 50,000 | Just above threshold and rounding |
| 999,990 | Active | 99,999 | Just below discount cap |
| 1,000,000 | Active | 100,000 | Exact discount cap |
| 1,000,010 | Active | 100,000 | Above discount cap |

Beyond single-variable boundaries, we must watch for **interactions between data fields**, such as subtotal 490,000 and shipping 20,000. This is the case that exposes the bug of mistakenly adding shipping.

### 7.3. Decision Table

| Valid Code? | Active? | Meets Threshold? | Already Applied? | Expected |
| --- | --- | --- | --- | --- |
| Yes | Yes | Yes | No | Apply discount once |
| Yes | Yes | No | No | No discount |
| Yes | No | Yes | No | No discount |
| No | Yes | Yes | No | No discount |
| Yes | Yes | Yes | Yes | Do not stack discount |

The table above shows **representative rules**, not an exhaustive table of all combinations. High-risk interactions require additional cases or a full decision table; untested conditions must not be assumed unimportant.

### 7.4. State Transitions and Action-Sequence Testing

Many defects only appear after **a sequence of operations**:

1. New order → apply code once.
2. Order with code applied → reapply.
3. Applied → reload → reapply.
4. Applied → change item quantity → recalculate.
5. Already paid → attempt to reapply code.
6. Two code-application requests arrive **nearly simultaneously**.

A passing sequential retry case **does not automatically prove** safe concurrency handling. For race condition bugs, check the final state in the DB/API, not just the two immediate responses.

### 7.5. Combining Data, State, and Environment

A defect may only manifest when **active code × applied order × slow network × two near-concurrent requests**. When multiple variables interact, we can use constrained combinatorial testing, pairwise testing, or hypothesis-driven exploratory testing.

Well-designed pairwise testing covers every pair of factor values, but **does not guarantee** finding bugs that occur only with three-way or higher interactions. For payment, access control, and critical data flows, add risk-driven cases.

## 8. What Does Test Coverage Tell Us and What Does It Not?

### 8.1. Different Coverage Types Have Different Meanings

| Coverage Type | What It Shows | What It Does Not Prove |
| --- | --- | --- |
| **Requirement coverage** | Which requirements are linked to tests or evidence | That each requirement is thoroughly tested and accurately reflects user needs |
| **Statement coverage** | Which code statements executed during tests | That all inputs, conditions, and outputs are correct |
| **Branch/decision coverage** | Which decision branches were executed | That all combinations and interactions were verified |
| **Condition coverage** | To what extent sub-conditions were tried true/false | That all causes of failure have been ruled out |
| **Environment coverage** | Which builds, devices, browsers, and configs were tested | That all environments and combinations work |
| **Risk coverage** | Which critical risks have test cases and evidence | That risk has been reduced to zero |

### 8.2. 100% Statement/Branch Coverage Can Still Miss Defects

Consider this intentionally flawed function:

~~~python
def eligible_for_save10(subtotal_vnd, shipping_vnd):
    if subtotal_vnd + shipping_vnd >= 500_000:
        return True
    return False
~~~

One test runs subtotal 600,000, shipping 0 to get True; another test runs subtotal 400,000, shipping 0 to get False. Both branches execute, so **branch coverage of the function can reach 100%** depending on the measurement tool. Yet the defect remains because subtotal 490,000, shipping 20,000 was never tested.

Coverage primarily answers **"which parts were traversed?"** To evaluate correctness, we must also ask **"traversed with what data, what oracle, and what assertions?"**

### 8.3. Mutation Testing: Deliberately Breaking Code to Evaluate Test Suite Strength

**Mutation testing** introduces small changes into code, such as altering a comparison operator or adding a wrong field in a calculation, then checks whether the test suite detects the difference.

If a faulty mutation still lets every test Pass, that signals missing distinguishing cases or assertions. However:

- Some mutations are **behaviorally equivalent** and cannot be detected by valid tests within the considered domain.
- Not every surviving mutant represents a real defect.
- A high mutation score does not prove the entire product is bug-free.

This is a way to evaluate **the sensitivity of a test suite**, not a certificate of "zero defects remaining."

## 9. Choosing Test Levels and Methods According to Risk

| Activity | Purpose in the Example | Limitation |
| --- | --- | --- |
| **Requirements review** | Confirm that item subtotal excludes shipping fee | Clear requirements do not prove code is correct |
| **Code review / static analysis** | Spot threshold expression using the wrong variable | Can miss runtime scenarios |
| **Unit/component test** | Verify discount function at threshold and cap boundaries | Does not test data from API/DB or order state |
| **Integration/API test** | Verify shipping and subtotal are passed properly; retries do not stack | Does not verify UI display or explanation |
| **System/end-to-end test** | User applies code and total payment displays correctly | One journey does not represent full load and environments |
| **Acceptance/validation** | Business and users evaluate fitness for use | User approval does not replace concurrency/security verification |
| **Operational monitoring** | Detect real-world discrepancies and post-release risk signals | May detect issues only after impact has occurred |

**Manual or automated** is an execution method, not a guarantee level. Good automation enables re-running cases with clear oracles; manual exploratory testing is valuable for unanticipated behaviors and user feedback. Combine them based on risk.

## 10. From Test Count to Risk-Based Prioritization

### 10.1. What Is Worth Testing First?

When resources are finite, prioritize failure modes with:

- **High impact:** wrong money, data loss, duplicate transactions, information leakage, disruption of critical services.
- **High likelihood or high exposure:** many users and transactions, frequently used features.
- **High change/complexity:** new code, multi-component integrations, defect history.
- **Hard to detect or recover from:** silent state corruption, delayed reconciliation.
- **Large evidence gaps:** critical requirements without tests or Blocked cases.

Scoring likelihood × impact can aid prioritization, but subjective scales are not exact statistical probabilities. Risks with exceptionally severe impact still require attention even if their likelihood is estimated as low.

### 10.2. SAVE10 Risk Matrix

| Risk | Consequence if Triggered | Priority Test Cases | Gaps to Watch |
| --- | --- | --- | --- |
| Wrong threshold applied | Unauthorized discount given | TC-05, values near 500,000 | Interactions with fees, taxes, other discounts |
| Discount exceeds cap | Revenue loss | 999,990, 1,000,000, 1,200,000 | Final calculated values on API and order |
| Code applied twice | Wrong money, reconciliation mismatch | Sequential and concurrent retries | Race conditions, timeouts |
| Expired code still accepted | Promotion policy violation | Before/at/after expiration timestamp | Timezones, clocks, and cache state |
| Misleading UI message | User misunderstands discount amount | Check UI/API/state together | Real-world experience and usage context |

**"Sufficient testing"** does not mean "every possibility has been tried," but rather having **enough evidence for a decision within acceptable risk limits**.

## 11. Reading Pass/Fail/Blocked Within Scope

### 11.1. Meaning Table

| Status | What Can Be Stated | What Cannot Be Stated |
| --- | --- | --- |
| **Pass** | Defined checks met expectations in that run | The entire feature has no defects |
| **Fail** | Discrepancy observed between actual and expected/assertion | Root cause is already confirmed before investigation |
| **Blocked** | Cannot execute/evaluate due to missing prerequisites | Test passed or failed |
| **Not Run** | Check has not been executed | Scenario is safe |
| **Skipped** | Case intentionally bypassed under run rules | Corresponding requirement is definitely verified |

Do not count **Blocked** as Pass or quietly drop it from reporting scope.

### 11.2. Two Ways of Calculating Pass Rate Yield Two Perspectives

For example, 120 test cases are designed: 90 Pass, 5 Fail, 15 Blocked, and 10 Not Run.

- **Pass rate over cases with Pass/Fail results:** \(90/95\approx94.7\%\).
- **Pass rate over all cases in scope:** \(90/120=75\%\).

The two ratios use different denominators. Disclose the denominator, scope, and suite quality before using rates for decision-making. **94.7% Pass does not mean the product is "94.7% bug-free."**

## 12. Reporting a Failure with Reproducible Evidence

### 12.1. Illustrative Defect Report Template

Suppose TC-05 was actually executed and the result differed from expected. The following report is a **simulated scenario**, not real product execution evidence:

| Field | Content |
| --- | --- |
| **Bug ID** | BUG-PROMO-001 |
| **Title** | SAVE10 applied when subtotal is 490,000 VND and shipping is 20,000 VND |
| **Requirement/Test** | R1, R2 / TC-05 |
| **Environment** | staging-test; build, config, and data recorded per run |
| **Precondition** | New cart; SAVE10 active; no code previously applied |
| **Input** | subtotal = 490000 VND; shipping = 20000 VND |
| **Steps** | Open cart → confirm subtotal/shipping → enter SAVE10 → Apply |
| **Expected** | No discount; total payment = 510,000 VND if no other charges |
| **Actual (simulated)** | Discount 49,000; total payment = 461,000 VND |
| **Evidence to capture** | Timestamp, request ID, logs, API response, final amount at authoritative source |
| **Hypothesis** | Threshold check may be adding shipping fee; requires investigation |
| **Proposed Severity** | High if monetary impact; determine per project criteria |

Reports must **separate observation from cause hypothesis**. A test can indicate a failure without pinpointing the exact faulty line of code.

### 12.2. Controlled Comparisons Help Narrow Down Conditions

Vary one factor at a time to see if the failure still occurs:

1. Keep subtotal 490,000, change shipping **20,000 → 0**.
2. Keep shipping 20,000, change subtotal **490,000 → 500,000**.
3. Keep data, change code status **active → inactive**.
4. Keep data, reset order state and re-run.
5. Keep data and state, run on another build or configuration.

Controlled comparisons help isolate trigger conditions. They are not absolute proof of root cause if other variables remain uncontrolled.

### 12.3. Retest and Regression Testing After a Fix

Once a defect is fixed:

- **Retest:** re-run TC-05 on the build containing the fix to confirm the original failure is gone.
- **Regression test:** re-run cases near threshold, cap, active/inactive code, and related flows to see whether the fix introduced new discrepancies.
- **Environment check:** confirm the right fix was actually deployed to the test environment.
- **Risk update:** are there still untested cases for concurrency, timeout, historical data, or other pricing rules?

A post-fix test Passing **only proves that scenario passes under the recorded conditions**, not that all defects have disappeared.

## 13. Writing a Test Summary and Deciding When to Stop Testing

### 13.1. A Good Report Answers Six Questions

1. **What was tested?** Features, requirements, risks, and exclusions.
2. **On which version?** Build, configuration, environment, data.
3. **What were the results?** Pass/Fail/Blocked/Not Run, with denominators stated.
4. **Which bugs matter?** Open defects, impact level, retest status.
5. **What remains unverified?** Combinations, environments, load, risks lacking evidence.
6. **Who decides the next step?** Actions, owners, timing, and risk-acceptance authority.

### 13.2. Evidence-Based Conclusion Template

> On build checkout-demo-A in staging-test, the team executed 73/80 test cases for SAVE10, with 70 Pass and 3 Fail. 5 cases remain Blocked due to the integration environment and 2 cases Not Run. A failure was observed with item subtotal 490,000 VND plus 20,000 VND shipping; insufficient evidence exists for concurrent retries and timeouts. The defect must be resolved, the fix verified, and monetary error risk reassessed before the release decision.

This is a **hypothetical report to illustrate how to write one**. The Pass rate is \(70/73\approx95.9\%\) of cases with Pass/Fail results; it does not mean "95.9% safe."

### 13.3. When Can Testing Stop?

Stopping testing is a decision about **risk, resources, and completion criteria**, not an assertion that the software has zero remaining defects. Conditions to consider:

- High-priority requirements and risks have results on the target build.
- Severe bugs are resolved and retested, or have a transparent risk-acceptance decision.
- Not Run or Blocked tests are listed alongside their impact.
- Oracles, data, and environments have appropriate reliability.
- Monitoring, recovery, and incident-response plans exist for uneliminated risks.
- Authorized stakeholders review the decision to release, delay, or do a limited release.

A fixed Pass rate cannot replace discussing **the impact of failure**.

## 14. Exceptions and Misconceptions About "Cannot Prove Zero Bugs"

### 14.1. Exhaustive Testing Within a Very Small Domain

Suppose a pure function accepts only **three valid values**, has no hidden state, does not depend on time/environment, and has a confirmed oracle. If all three values are tested, we have complete evidence for **the defined domain**.

Yet the conclusion still rests on assumptions: the real domain truly has only three values, the test harness is correct, the product runs the exact tested build, and there are no out-of-scope inputs or side effects. That is the difference between **conditional assurance in a finite domain** and **claiming the software has no bugs of any kind**.

### 14.2. Formal Verification Can Prove Properties Under Explicit Assumptions

**Formal verification** uses mathematical reasoning and models to prove certain properties within explicit scope and assumptions. For example, one can prove that an algorithmic model maintains the invariant that the discount never exceeds the cap across all modeled values.

We must still ask:

- Does the model accurately capture real data, state, and interactions?
- Do the implemented code and libraries match the model?
- Does the specification meet real user needs?
- Are other properties like reliability, privacy, and UX covered by the proof?

Hence, the existence of methods to prove **specific properties** does not make the claim "the system has no bugs whatsoever" valid.

### 14.3. Running Many Times Without Errors Does Not Imply Zero Failure Probability

Suppose 1,000 requests run and no duplicate transactions occur. What can be reported is **no failure was observed in 1,000 runs under the described conditions**.

Making statistical confidence claims about failure rates further requires considering sampling method, independence of runs, distributions, operational conditions, and failure definitions. Running the same simple value 1,000 times does not test tough scenarios like concurrent contention or network loss.

## 15. Common Misconceptions

| Misconception | Problem | Better Practice |
| --- | --- | --- |
| "Running lots of tests guarantees no bugs remain." | Many cases may repeat the same path | Choose discriminating data and cover risks |
| "Seeing no failure means there is no defect." | Defect may remain untriggered or unobserved | Test boundaries, states, environments, concurrency |
| "A failing test is definitely a developer bug." | Oracle, data, fixture, or environment may be wrong | Investigate and save evidence before concluding |
| "100% Pass means 100% quality." | Pass depends only on the chosen test set and measurement | State scope, denominators, untested cases, and risks |
| "100% coverage proves code is correct." | Coverage does not evaluate assertions or all combinations | Combine coverage with test design and reviews |
| "Once a bug is fixed, no more testing is needed." | Fix may be incomplete or cause regressions | Retest original bug and affected areas |
| "If it can't be reproduced, close/delete the bug." | Data, state, timing, and logs may be missing | Recreate conditions, document investigation limits |
| "Automating everything is enough." | Scripts may lack representative oracles, data, and environments | Combine automation, manual testing, reviews, validation |
| "Passing tests are useless because they didn't find bugs." | Passing tests still produce evidence within test scope | Evaluate based on risk and the claims tested |

## 16. Practice Exercise: From 40 Passing Tests to a Counterexample

### 16.1. Problem Statement

A meeting-room booking system has the following hypothetical requirements:

- **B1:** Do not allow two **Confirmed** bookings for the same room and time slot when the room has capacity for one meeting.
- **B2:** Resending the same request with the same idempotency key does not create an extra booking.
- **B3:** Accept only the **08:00–18:00** window in the agreed local timezone.
- **B4:** When a request does not succeed, the UI must not display "Booking successful."

The team ran **40 test cases**, all selecting an available room, sending a single request, and checking the success popup. All 40 Passed. A colleague states: "The booking feature has no bugs."

**Your tasks:**

1. Write **two sentences** explaining why that statement is not adequately justified.
2. Identify **three missing groups of conditions** in the test suite.
3. Design **two new test cases** for double-booking risk or time limits. Each test needs an ID, precondition, data, steps, expected, actual (leave blank), and evidence.
4. Name **two observation points** besides the popup to verify there are truly no duplicate bookings.
5. Suppose two concurrent requests both receive success, yet the DB has only one Confirmed booking: which claim and oracle do you need to revisit?
6. Write a **one-paragraph test summary** stating current results, limitations, and next testing recommendations.
7. List at least **two untested risks**, even after the two new tests Pass.

### 16.2. Sample Test Case for Reference

**TC-ROOM-CONCURRENT-01 — Two accounts concurrently book one room for the same time slot**

| Field | Content |
| --- | --- |
| **Requirement** | B1 |
| **Precondition** | Room P is available for 09:00–10:00; capacity is strictly one; build and DB state defined |
| **Data** | Two test accounts, same room and time, two independent requests |
| **Steps** | Verify room is available → send two requests nearly simultaneously → wait for processing to complete → check responses and DB state |
| **Expected** | At most one Confirmed booking for that room/time; each request response conforms to contract |
| **Actual** | Leave blank until executed |
| **Evidence** | Request IDs, timestamps with timezone, two responses, final DB state, and relevant logs |
| **Initial Status** | Not Run |

Sending two requests **nearly simultaneously** differs from sending them **sequentially**. Even if this test Passes, retries after timeout, slow queues, or version transitions must still be evaluated to understand remaining risks.

### 16.3. Solution Hints and Self-Assessment

| Question | Hint |
| --- | --- |
| **What do 40 passing tests tell us?** | Single-request flows on available rooms passed in the tested setup; insufficient to conclude all cases work |
| **Missing conditions** | Concurrency, retries, 08:00/18:00 boundaries, timezones, network errors, DB state |
| **Double-booking oracle** | Count of valid Confirmed bookings for the same room/time does not exceed one; responses conform to contract |
| **Observations beyond popup** | Booking list from authoritative API, DB record count, transaction logs |
| **Two success responses but one DB booking** | Must distinguish idempotency contract from two independent requests; a response bug may exist even if final data is right |
| **Appropriate conclusion** | "40/40 single-booking cases on available rooms Passed; concurrency, retries, and time boundaries have not been tested, so unassessed risks remain." |

**Self-check:** A test is useful when someone else can recreate its conditions, determine the expected result from a valid source, observe the right final state, and explain **why the chosen test condition can detect a specific failure mode**.

## 17. Summary: Reducing Uncertainty with Clearly Bounded Evidence

Testing helps uncover **what software gets wrong** when given appropriate data, state, environments, and observation points. A failure against a reliable oracle is a concrete counterexample to requirement conformance. Many passing tests provide positive evidence within the tested scope, but do not prove all defects have vanished.

Responsible testers shift the question from **"How many tests did we run?"** to:

**"Which risks were verified, on which build and conditions, with what evidence; what remains unknown and what action is needed next?"**

That is how we apply the principle **testing shows the presence of defects** to test case design, coverage evaluation, team communication, and risk-based quality decisions.
